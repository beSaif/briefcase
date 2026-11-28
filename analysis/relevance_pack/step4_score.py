"""Step 4: relevance score = rules + card fields + judge verdict (logistic regression), checked time-honestly,
then fitted on all 220 labelled rulings and applied to the 98 Q2/2026 rulings.

Features
  rules  is_uv (accident/military insurance), iv_not_dismissed (disability ruling that was not simply dismissed)
  card   card_rule_work (interpret | refine | extend | depart), card_fact_only (apply_to_facts | arbitrariness_only),
         card_full_review, card_insured_wins
  judge  own_legal_point, one-hot verdict (new_aspect | departure | applied | different_issue)
Checks: fit on one labelled quarter, test on the other, both directions (Q4→Q1, Q1→Q4).
Q2 list = rule flag (UV/MV, or IV not dismissed) ∪ score ≥ cut-off (cut-off: median F2-optimal value over 20 repeated 5-fold CVs on the 220).
Outputs: output/q2_2026_relevance.csv, output/report.md
Run: uv run --no-project --with pandas --with scikit-learn python analysis/relevance_pack/step4_score.py
"""
import json
import os

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import config as C
import data as D
from metrics import auc, best_cutoff, f2
from prompts_judge import VERDICTS

RULES = ["is_uv", "iv_not_dismissed"]
CARD = ["card_rule_work", "card_fact_only", "card_full_review", "card_insured_wins"]
JUDGE = ["own_legal_point"] + [f"v_{v}" for v in VERDICTS]
VERSIONS = {"rules only": RULES, "rules + judge": RULES + JUDGE, "rules + cards": RULES + CARD,
            "rules + cards + judge": RULES + CARD + JUDGE}
FINAL = VERSIONS["rules + cards + judge"]
LABEL = {"card_rule_work": "court refines/interprets a rule", "card_full_review": "full legal review",
         "card_fact_only": "court only applies law to facts", "card_insured_wins": "insured person wins"}


def model():
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.5, class_weight="balanced", max_iter=1000))


def read_jsonl(name):
    return {r["case_number"]: r for r in map(json.loads, open(os.path.join(C.OUTPUT, name), encoding="utf-8"))}


def features(split):
    df = D.cases(split)
    cards = {k: v.get("card") or {} for k, v in read_jsonl(f"cards_{split}.jsonl").items()}
    judge = {k: v.get("output") or {} for k, v in read_jsonl(f"judge_{split}.jsonl").items()}
    refs = {k: v.get("references") or [] for k, v in read_jsonl(f"judge_{split}.jsonl").items()}
    get = lambda c, k: str(cards.get(c, {}).get(k) or "")  # noqa: E731
    df["is_uv"] = (df.area == "UV/MV").astype(int)
    df["iv_not_dismissed"] = ((df.area == "IV") & (df.outcome != "dismissed")).astype(int)
    df["card_rule_work"] = df.case_number.map(lambda c: int(get(c, "court_action") in ("interpret", "refine", "extend", "depart")))
    df["card_fact_only"] = df.case_number.map(lambda c: int(get(c, "court_action") in ("apply_to_facts", "arbitrariness_only")))
    df["card_full_review"] = df.case_number.map(lambda c: int(get(c, "standard_of_review") == "full"))
    df["card_insured_wins"] = df.case_number.map(lambda c: int(get(c, "winner") in ("insured", "mixed")))
    df["own_legal_point"] = df.case_number.map(lambda c: int(bool(judge.get(c, {}).get("own_legal_point_bool"))))
    for v in VERDICTS:
        df[f"v_{v}"] = df.case_number.map(lambda c, v=v: int(judge.get(c, {}).get("verdict") == v))
    df["verdict"] = df.case_number.map(lambda c: judge.get(c, {}).get("verdict"))
    df["judge_reason"] = df.case_number.map(lambda c: judge.get(c, {}).get("reason"))
    df["closest_suva_pick"] = df.case_number.map(lambda c: (refs.get(c) or [None])[0])
    for k in ("court_action", "standard_of_review", "legal_question", "rule_stated"):
        df[k] = df.case_number.map(lambda c, k=k: cards.get(c, {}).get(k))
    df["rule_flag"] = (df.is_uv == 1) | (df.iv_not_dismissed == 1)
    return df


CV_REPEATS = 20


def fit_cutoff(df, cols, base=None):
    """Median F2-optimal cut-off over 20 repeated 5-fold CVs (one CV run alone is fragile: its cut-off ranged
    0.19–0.99 across seeds). Rows are sorted by case number first, so file order cannot change the result.
    Returns (median CV F2, median cut-off)."""
    order = df.case_number.argsort().values
    X, y = df[cols].values[order], df.y.values.astype(bool)[order]
    b = None if base is None else np.asarray(base, bool)[order]
    runs = [best_cutoff(cross_val_predict(model(), X, y, cv=StratifiedKFold(5, shuffle=True, random_state=s),
                                          method="predict_proba")[:, 1], y, b) for s in range(CV_REPEATS)]
    return float(np.median([r[0] for r in runs])), float(np.median([r[1] for r in runs]))


def main():
    tr = features("train")
    L = ["# Relevance pack: result", ""]
    L += ["## 1. Time-honest check on the labelled quarters (fit on one, test on the other)", "",
          "| fit → test | version | AUC | AUC within UV | AUC within IV | F2 | recall | picks in top 30 |",
          "|---|---|---:|---:|---:|---:|---:|---:|"]
    for a_q, b_q in (C.FIT_QUARTERS, C.FIT_QUARTERS[::-1]):
        a, b = tr[tr.quarter == a_q], tr[tr.quarter == b_q]
        yb = b.y.values.astype(bool)
        r = f2(b.rule_flag, yb)
        L.append(f"| {a_q} → {b_q} | fixed rule (list only) | – | – | – | {r['f2']:.3f} | {r['recall']:.2f} | – |")
        for name, cols in VERSIONS.items():
            _, t = fit_cutoff(a, cols)
            p = model().fit(a[cols], a.y.astype(bool)).predict_proba(b[cols])[:, 1]
            m = f2(p >= t, yb)
            uv, iv = (b.area == "UV/MV").values, (b.area == "IV").values
            fmt = lambda v: "–" if v is None else f"{v:.3f}"  # noqa: E731
            L.append(f"| {a_q} → {b_q} | {name} | {fmt(auc(p, yb))} | {fmt(auc(p[uv], yb[uv]))} | {fmt(auc(p[iv], yb[iv]))} | "
                     f"{m['f2']:.3f} | {m['recall']:.2f} | {int(yb[np.argsort(-p)[:30]].sum())} of {int(yb.sum())} |")

    # final model on all 220 → the 98
    cv_f2, cut = fit_cutoff(tr, FINAL, base=tr.rule_flag.values)
    fm = model().fit(tr[FINAL], tr.y.astype(bool))
    w = dict(zip(FINAL, fm.named_steps["logisticregression"].coef_[0]))
    te = features("test")
    te["score"] = fm.predict_proba(te[FINAL])[:, 1]
    te["model_flag"] = te.score >= cut
    te["relevant"] = te.rule_flag | te.model_flag
    te["why"] = te.apply(lambda r: "; ".join(LABEL[c] for c in CARD if w[c] > 0.05 and r[c] == 1), axis=1)
    out = te.sort_values("score", ascending=False).reset_index(drop=True)
    out.insert(0, "rank", out.index + 1)
    cols = ["rank", "case_number", "area", "outcome", "score", "relevant", "rule_flag", "model_flag", "verdict",
            "court_action", "standard_of_review", "why", "closest_suva_pick", "legal_question", "rule_stated",
            "judge_reason", "json_file"]
    out[cols].to_csv(os.path.join(C.OUTPUT, "q2_2026_relevance.csv"), index=False)

    L += ["", "## 2. Final model (fitted on all 220 labelled rulings, 59 picks)", "",
          "Weights (standardised): " + ", ".join(f"`{c}` {v:+.2f}" for c, v in sorted(w.items(), key=lambda x: -abs(x[1]))),
          "", f"Cut-off {cut:.3f} (median over {CV_REPEATS} repeated 5-fold CVs): cross-validated F2 of the list (rule ∪ score ≥ cut-off) on the 220 = {cv_f2:.3f}.", "",
          f"## 3. Q2/2026: {int(out.relevant.sum())} of {len(out)} rulings flagged relevant", "",
          f"Rule flags {int(out.rule_flag.sum())}, score flags {int(out.model_flag.sum())}, "
          f"added by the score only {int((out.model_flag & ~out.rule_flag).sum())}. "
          f"UV/MV flagged {int((out.relevant & (out.area == 'UV/MV')).sum())} of {int((out.area == 'UV/MV').sum())}, "
          f"IV flagged {int((out.relevant & (out.area == 'IV')).sum())} of {int((out.area == 'IV').sum())}.", "",
          "Judge verdicts: " + ", ".join(f"{k} {v}" for k, v in out.verdict.fillna("unparsed").value_counts().items()), "",
          "| # | case | area | score | verdict | court action | why higher | closest Suva pick | legal question |",
          "|---:|---|---|---:|---|---|---|---|---|"]
    for r in out.head(30).itertuples():
        L.append(f"| {r.rank} | {r.case_number} | {r.area} | {r.score:.2f} | {r.verdict} | {r.court_action} | {r.why or '–'} | "
                 f"{r.closest_suva_pick} | {str(r.legal_question)[:110]} |")
    open(os.path.join(C.OUTPUT, "report.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L[:20]))
    print(f"→ {os.path.join(C.OUTPUT, 'q2_2026_relevance.csv')}, report.md")


if __name__ == "__main__":
    main()
