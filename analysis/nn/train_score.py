"""Relevance score = P(Suva picks the ruling): logistic regression fitted on 2025 Q4, tested unchanged on 2026 Q1.

Features per gated train ruling:
  rules     is_uv (accident/military insurance), iv_not_dismissed (disability case that was not simply dismissed)
  matching  csls (match strength to picked rulings), mutual, pair_shares_article, interp_in_pair, shares_article
  judge     own_legal_point, verdict one-hot (new_aspect, departure, applied, different_issue)
Versions compared on Q1: rules only · rules + matching · rules + judge · all.
Cut-off for F2: chosen on Q4 from 5-fold cross-validated probabilities, then applied unchanged to Q1.
Writes analysis/output/nn_train_report.md and nn_train/scores_q1.csv.
Run: uv run --no-project --with pandas --with scikit-learn python analysis/nn/train_score.py
"""
import json
import os

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import nn_common as N
from probe_common import auc, classification_metrics

DIR = os.path.join(N.OUT, "nn_train")
JUDGE_RUN = os.path.join(N.OUT, "llm_probe", "apertus-v1-5-70b-judge-v1.jsonl")
REPORT = os.path.join(N.OUT, "nn_train_report.md")
VERDICTS = ("new_aspect", "departure", "applied", "different_issue")
L = []


def emit(s=""):
    print(s)
    L.append(s)


def load():
    f = pd.read_csv(os.path.join(DIR, "features.csv"))
    f["is_uv"] = (f.area == "UV/MV").astype(int)
    f["iv_not_dismissed"] = ((f.area == "IV") & (f.outcome != "dismissed")).astype(int)
    f["shares_article"] = (f.n_shared_articles > 0).astype(int)
    for c in ("mutual", "pair_shares_article"):
        f[c] = f[c].astype(int)
    j = {}
    for line in open(JUDGE_RUN, encoding="utf-8"):
        r = json.loads(line)
        j[r["case_number"]] = r["output"] or {}
    f["judge_ok"] = f.case_number.map(lambda c: bool(j.get(c, {}).get("parse_ok"))).astype(int)
    f["own_legal_point"] = f.case_number.map(lambda c: int(bool(j.get(c, {}).get("own_legal_point_bool"))))
    for v in VERDICTS:
        f[f"v_{v}"] = f.case_number.map(lambda c, v=v: int(j.get(c, {}).get("verdict") == v))
    f["judge_reason"] = f.case_number.map(lambda c: j.get(c, {}).get("reason"))
    return f


SETS = {
    "rules only": ["is_uv", "iv_not_dismissed"],
    "rules + matching": ["is_uv", "iv_not_dismissed", "csls", "mutual", "pair_shares_article", "interp_in_pair", "shares_article"],
    "rules + judge": ["is_uv", "iv_not_dismissed", "own_legal_point"] + [f"v_{v}" for v in VERDICTS],
    "all": ["is_uv", "iv_not_dismissed", "csls", "mutual", "pair_shares_article", "interp_in_pair", "shares_article",
            "own_legal_point"] + [f"v_{v}" for v in VERDICTS],
}


def model():
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.5, class_weight="balanced", max_iter=1000))


def best_threshold(p, y):
    best = (-1, 0.5)
    for t in np.unique(p):
        m = classification_metrics(list(zip(p >= t, y)))
        if m["f2"] > best[0]:
            best = (m["f2"], t)
    return best[1]


def sub_auc(p, y, mask):
    v = auc(list(zip(p[mask], y[mask])))
    return "–" if v is None else f"{v:.3f}"


def main():
    f = load()
    tr, te = f[f.quarter == "2025 Q4"], f[f.quarter == "2026 Q1"]
    ytr, yte = tr.y.values.astype(bool), te.y.values.astype(bool)
    emit("# Relevance score on the training data: fitted on 2025 Q4, tested on 2026 Q1")
    emit("")
    emit(f"Q4: {len(tr)} gated rulings, {int(ytr.sum())} Suva picks. Q1: {len(te)} gated rulings, {int(yte.sum())} picks. "
         f"Judge parsed for {int(f.judge_ok.sum())} of {len(f)}.")
    # judge on its own: pick rate per verdict / own point, per quarter
    emit("")
    emit("## 1. The judge on its own: how often did Suva pick a ruling, per answer?")
    emit("")
    emit("| judge answer | Q4 picked / n | Q1 picked / n |")
    emit("|---|---|---|")
    for col, name in [("own_legal_point", "own legal point = yes")] + [(f"v_{v}", f"verdict = {v}") for v in VERDICTS]:
        a = tr[tr[col] == 1]
        b = te[te[col] == 1]
        emit(f"| {name} | {int(a.y.sum())} / {len(a)} ({a.y.mean() if len(a) else 0:.0%}) | {int(b.y.sum())} / {len(b)} ({b.y.mean() if len(b) else 0:.0%}) |")
    emit(f"| everything (base rate) | {int(tr.y.sum())} / {len(tr)} ({tr.y.mean():.0%}) | {int(te.y.sum())} / {len(te)} ({te.y.mean():.0%}) |")

    # rules baseline as in theory.md
    rb = ((te.area == "UV/MV") | (te.outcome != "dismissed")).values
    mr = classification_metrics(list(zip(rb, yte)))
    emit("")
    emit("## 2. Score versions on Q1 (never seen while fitting)")
    emit("")
    emit(f"Rules baseline (UV on the merits + IV not dismissed, a fixed rule): F2 **{mr['f2']:.3f}** "
         f"(precision {mr['precision']:.2f}, recall {mr['recall']:.2f}, {mr['tp'] + mr['fp']} flagged).")
    emit("")
    emit("| version | AUC | AUC within UV | AUC within IV | F2 at Q4 cut-off | precision | recall | flagged | picks in top 30 |")
    emit("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    cv = StratifiedKFold(5, shuffle=True, random_state=0)
    out = {}
    for name, cols in SETS.items():
        p_cv = cross_val_predict(model(), tr[cols], ytr, cv=cv, method="predict_proba")[:, 1]
        t = best_threshold(p_cv, ytr)
        m = model().fit(tr[cols], ytr)
        p = m.predict_proba(te[cols])[:, 1]
        cm = classification_metrics(list(zip(p >= t, yte)))
        top30 = int(yte[np.argsort(-p)[:30]].sum())
        out[name] = (m, p, cols)
        emit(f"| {name} | {auc(list(zip(p, yte))):.3f} | {sub_auc(p, yte, (te.area == 'UV/MV').values)} | "
             f"{sub_auc(p, yte, (te.area == 'IV').values)} | {cm['f2']:.3f} | {cm['precision']:.2f} | {cm['recall']:.2f} | "
             f"{cm['tp'] + cm['fp']} | {top30} of {int(yte.sum())} |")

    m, p, cols = out["all"]
    coef = m.named_steps["logisticregression"].coef_[0]
    emit("")
    emit("## 3. What the full score relies on (standardised weights, fitted on Q4)")
    emit("")
    emit("| feature | weight |")
    emit("|---|---:|")
    for c, w in sorted(zip(cols, coef), key=lambda x: -abs(x[1])):
        emit(f"| {c} | {w:+.2f} |")
    s = te[["case_number", "area", "outcome", "y", "match", "csls", "mutual", "own_legal_point", "judge_reason"]].copy()
    s["score_all"] = np.round(p, 4)
    s["verdict"] = te[[f"v_{v}" for v in VERDICTS]].idxmax(axis=1).str[2:].where(te.judge_ok == 1)
    s.sort_values("score_all", ascending=False).to_csv(os.path.join(DIR, "scores_q1.csv"), index=False)
    emit("")
    emit(f"Q1 scores per ruling: `{os.path.relpath(os.path.join(DIR, 'scores_q1.csv'), N.OUT)}`")
    with open(REPORT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"→ {REPORT}")


if __name__ == "__main__":
    main()
