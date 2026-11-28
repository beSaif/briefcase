"""Step 5 of the knowledge approach: do the mined operators predict Suva's picks? Then score the 98 Q2/2026 rulings.

A. Per operator: within-area AUC of P(yes) on Q4 and on Q1 (direction-free); "stable" = same side of 0.5 in both
   quarters, at least 0.05 away from 0.5 in each. (Information only: stability uses Q1, so it is NOT used for test B.)
B. Time-honest test: logistic regression fitted on Q4 with rules + ALL operators (L1, so it picks its own subset),
   cut-off from 5-fold CV on Q4, evaluated on Q1. Compared with rules only and with rules + judge v1 (train_score.py).
C. Final model for the 98: refit on all 220 with rules + stable operators; per ruling the score, the operators that
   pushed it up, and the card's legal point (the explanation).
Writes analysis/output/kb_report.md and analysis/output/kb/scores_test.csv
Run: uv run --no-project --with pandas --with scikit-learn python analysis/kb/score.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "llm_probe"), os.path.join(HERE, "..", "nn")]

import nn_common as N  # noqa: E402
import train_score as T  # noqa: E402
from probe_common import auc, classification_metrics  # noqa: E402

KB = os.path.join(N.OUT, "kb")
REPORT = os.path.join(N.OUT, "kb_report.md")
RULES = ["is_uv", "iv_not_dismissed"]
JUDGE = ["own_legal_point"] + [f"v_{v}" for v in T.VERDICTS]
CARD = ["card_rule_work", "card_fact_only", "card_full_review", "card_insured_wins"]
CARD_NN = ["card_margin", "card_knn"]  # nearest neighbours on the cards (card_nn.py)
MATCH = ["csls", "mutual", "pair_shares_article"]  # passage nearest neighbours (train_match.py)


def card_features(df, card):
    """Structured card fields as 0/1 features (missing card → 0)."""
    get = lambda c, k: str(card.get(c, {}).get(k) or "")  # noqa: E731
    df["card_rule_work"] = df.case_number.map(lambda c: int(get(c, "court_action") in ("interpret", "refine", "extend", "depart")))
    df["card_fact_only"] = df.case_number.map(lambda c: int(get(c, "court_action") in ("apply_to_facts", "arbitrariness_only")))
    df["card_full_review"] = df.case_number.map(lambda c: int(get(c, "standard_of_review") == "full"))
    df["card_insured_wins"] = df.case_number.map(lambda c: int(get(c, "winner") in ("insured", "mixed")))
    return df
L = []


def emit(s=""):
    print(s)
    L.append(s)


def l1_model(C=0.3):
    return make_pipeline(StandardScaler(), LogisticRegression(l1_ratio=1.0, solver="liblinear", C=C,
                                                              class_weight="balanced", max_iter=2000))


def area_auc(df, col, area):
    s = df[df.area == area]
    v = auc(list(zip(s[col], s.y.astype(bool))))
    return v


def cards(split):
    out = {}
    for line in open(os.path.join(KB, f"cards_{split}.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        out[r["case_number"]] = r.get("card") or {}
    return out


def main():
    ops = json.load(open(os.path.join(KB, "operators_v1.json"), encoding="utf-8"))
    ids = [o["id"] for o in ops]
    feat = T.load()  # rules + matching + judge v1 features for the 220
    tr_ops = pd.read_csv(os.path.join(KB, "operators_train.csv"))
    f = feat.merge(tr_ops[["case_number"] + ids], on="case_number", how="left")
    f[ids] = f[ids].fillna(0.5)  # unanswered operator → neutral
    f = card_features(f, cards("train"))
    nn = pd.read_csv(os.path.join(KB, "card_nn_train.csv"))[["case_number"] + CARD_NN]
    f = f.merge(nn, on="case_number", how="left")
    f[CARD_NN] = f[CARD_NN].fillna(f[CARD_NN].mean())
    q4, q1 = f[f.quarter == "2025 Q4"], f[f.quarter == "2026 Q1"]

    emit("# Knowledge approach: legal-point cards + mined yes/no operators")
    emit("")
    emit(f"{len(ids)} operators mined from 2025 Q4 only. Train: {len(f)} rulings ({len(q4)} Q4, {len(q1)} Q1). "
         f"Operators fully answered for {int((tr_ops.answered == len(ids)).sum())} of {len(tr_ops)}.")
    emit("")
    emit("## A. Each operator on its own (AUC of P(yes) within an area; 0.5 = no signal, <0.5 = 'yes' means fewer picks)")
    emit("")
    emit("| operator | meaning | dir | UV Q4 | UV Q1 | IV Q4 | IV Q1 | stable in |")
    emit("|---|---|---|---:|---:|---:|---:|---|")
    stable = []
    for o in ops:
        c = o["id"]
        vals = {(a, q): area_auc(d, c, a) for a in ("UV/MV", "IV") for q, d in (("Q4", q4), ("Q1", q1))}
        where = []
        for a in ("UV/MV", "IV"):
            v4, v1 = vals[(a, "Q4")], vals[(a, "Q1")]
            if v4 is not None and v1 is not None and (v4 - .5) * (v1 - .5) > 0 and min(abs(v4 - .5), abs(v1 - .5)) >= .05:
                where.append(a)
        if where:
            stable.append(c)
        fmt = lambda v: "–" if v is None else f"{v:.2f}"  # noqa: E731
        emit(f"| `{c}` | {o['en']} | {o.get('direction')} | {fmt(vals[('UV/MV', 'Q4')])} | {fmt(vals[('UV/MV', 'Q1')])} | "
             f"{fmt(vals[('IV', 'Q4')])} | {fmt(vals[('IV', 'Q1')])} | {', '.join(where) or '–'} |")
    emit("")
    emit(f"Stable operators: {len(stable)} of {len(ids)}.")

    emit("")
    emit("## B. Time-honest test: fitted on Q4, evaluated on Q1")
    emit("")
    emit("| version | AUC | AUC within UV | AUC within IV | F2 at Q4 cut-off | recall | flagged | picks in top 30 |")
    emit("|---|---:|---:|---:|---:|---:|---:|---:|")
    ytr, yte = q4.y.values.astype(bool), q1.y.values.astype(bool)
    cv = StratifiedKFold(5, shuffle=True, random_state=0)
    versions = {"rules only": (RULES, T.model), "rules + judge v1": (RULES + JUDGE, T.model),
                "rules + card fields": (RULES + CARD, T.model),
                "rules + card fields + judge v1": (RULES + CARD + JUDGE, T.model),
                "rules + card NN": (RULES + CARD_NN, T.model),
                "rules + card fields + card NN": (RULES + CARD + CARD_NN, T.model),
                "rules + card fields + card NN + judge v1": (RULES + CARD + CARD_NN + JUDGE, T.model),
                "rules + card fields + card NN + judge v1 + passage NN": (RULES + CARD + CARD_NN + JUDGE + MATCH, T.model),
                "rules + card fields + operators (L1)": (RULES + CARD + ids, l1_model),
                "rules + operators (L1)": (RULES + ids, l1_model), "rules + judge v1 + operators (L1)": (RULES + JUDGE + ids, l1_model)}
    fitted = {}
    for name, (cols, mk) in versions.items():
        p_cv = cross_val_predict(mk(), q4[cols], ytr, cv=cv, method="predict_proba")[:, 1]
        t = T.best_threshold(p_cv, ytr)
        m = mk().fit(q4[cols], ytr)
        p = m.predict_proba(q1[cols])[:, 1]
        cm = classification_metrics(list(zip(p >= t, yte)))
        fitted[name] = (m, cols)
        emit(f"| {name} | {auc(list(zip(p, yte))):.3f} | {T.sub_auc(p, yte, (q1.area == 'UV/MV').values)} | "
             f"{T.sub_auc(p, yte, (q1.area == 'IV').values)} | {cm['f2']:.3f} | {cm['recall']:.2f} | {cm['tp'] + cm['fp']} | "
             f"{int(yte[np.argsort(-p)[:30]].sum())} of {int(yte.sum())} |")
    rb = ((q1.area == "UV/MV") | (q1.outcome != "dismissed")).values
    mr = classification_metrics(list(zip(rb, yte)))
    emit("")
    emit(f"Fixed rule (UV/MV + IV not dismissed) on Q1: F2 **{mr['f2']:.3f}** (recall {mr['recall']:.2f}, {mr['tp'] + mr['fp']} flagged).")
    m, cols = fitted["rules + operators (L1)"]
    coef = m.named_steps["logisticregression"].coef_[0]
    emit("")
    emit("Operators the Q4 model kept (non-zero L1 weight, standardised):")
    emit("")
    for c, w in sorted(zip(cols, coef), key=lambda x: -abs(x[1])):
        if abs(w) > 1e-6:
            emit(f"- `{c}` {w:+.2f}")

    # C. final model on all 220 → the 98: the best time-honest version from B (rules + card fields)
    final_cols = RULES + CARD
    fm = T.model().fit(f[final_cols], f.y.values.astype(bool))
    te = N.test_cases()[["case_number", "area", "outcome"]].copy()
    card = cards("test")
    te["is_uv"] = (te.area == "UV/MV").astype(int)
    te["iv_not_dismissed"] = ((te.area == "IV") & (te.outcome != "dismissed")).astype(int)
    te = card_features(te, card)
    te["score"] = fm.predict_proba(te[final_cols])[:, 1]
    w = dict(zip(final_cols, fm.named_steps["logisticregression"].coef_[0]))
    label = {"card_rule_work": "court refines/interprets a rule", "card_fact_only": "court only applies law to facts",
             "card_full_review": "full legal review", "card_insured_wins": "insured person wins (fully or partly)"}

    def why(r):  # the card facts that raise the score: a 'yes' on a positive weight, or a 'no' on a negative one
        out = []
        for c in CARD:
            if w[c] > 0.05 and r[c] == 1:
                out.append(label[c])
            elif w[c] < -0.05 and r[c] == 0:
                out.append("not: " + label[c])
        return "; ".join(out)

    te["why_up"] = te.apply(why, axis=1)
    te["court_action"] = te.case_number.map(lambda c: card.get(c, {}).get("court_action"))
    te["legal_question"] = te.case_number.map(lambda c: card.get(c, {}).get("legal_question"))
    te["rule_stated"] = te.case_number.map(lambda c: card.get(c, {}).get("rule_stated"))
    te["has_card"] = te.case_number.isin(card.keys()) & te.case_number.map(lambda c: bool(card.get(c)))
    te["rule_flag"] = (te.is_uv == 1) | (te.iv_not_dismissed == 1)
    out = te[["case_number", "area", "score", "rule_flag", "has_card", "court_action", "why_up", "legal_question",
              "rule_stated"]].sort_values("score", ascending=False)
    out.to_csv(os.path.join(KB, "scores_test.csv"), index=False)
    emit("")
    emit(f"## C. Q2/2026: {len(out)} rulings scored with rules + card fields (fitted on all 220)")
    emit("")
    emit("Weights (standardised): " + ", ".join(f"`{c}` {v:+.2f}" for c, v in sorted(w.items(), key=lambda x: -abs(x[1]))))
    emit("")
    emit(f"Rule flags {int(out.rule_flag.sum())} of {len(out)}; cards missing for {int((~out.has_card).sum())}. Top 15 by score:")
    emit("")
    emit("| case | area | score | court action | why higher | legal question |")
    emit("|---|---|---:|---|---|---|")
    for r in out.head(15).itertuples():
        emit(f"| {r.case_number} | {r.area} | {r.score:.2f} | {r.court_action} | {r.why_up or '–'} | {str(r.legal_question)[:140]} |")
    emit("")
    emit("## Operator texts (DE · FR)")
    emit("")
    for o in ops:
        emit(f"- `{o['id']}` ({o.get('direction')}, {o.get('scope')}): {o['de']} · {o['fr']}")
    with open(REPORT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"→ {REPORT}")


if __name__ == "__main__":
    main()
