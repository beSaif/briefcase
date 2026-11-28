"""Final Q2/2026 result: relevance score = rules + card fields + judge v1, fitted on ALL 220 labelled rulings.

List (for F2) = rule flag (UV/MV, or IV not dismissed) ∪ score ≥ cut-off; the cut-off maximises F2 on 5-fold
cross-validated probabilities over the 220. Order = score. Reasoning = card (legal question, rule stated,
what the court did) + judge (verdict, reason, closest Suva pick).
Writes analysis/output/kb/q2_2026_final.csv and analysis/output/kb_q2_report.md
Run: uv run --no-project --with pandas --with scikit-learn python -W ignore analysis/kb/final_q2.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, cross_val_predict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "llm_probe"), os.path.join(HERE, "..", "nn")]

import nn_common as N  # noqa: E402
import score as S  # noqa: E402
import train_score as T  # noqa: E402
from probe_common import classification_metrics  # noqa: E402

KB = os.path.join(N.OUT, "kb")
COLS = S.RULES + S.CARD + S.JUDGE
REPORT = os.path.join(N.OUT, "kb_q2_report.md")


def main():
    tr = S.card_features(T.load(), S.cards("train"))
    y = tr.y.values.astype(bool)
    cv = StratifiedKFold(5, shuffle=True, random_state=0)
    p_cv = cross_val_predict(T.model(), tr[COLS], y, cv=cv, method="predict_proba")[:, 1]
    rule_tr = ((tr.area == "UV/MV") | (tr.outcome != "dismissed")).values
    # cut-off for the union list, chosen on the 220 (cross-validated)
    best = max((classification_metrics(list(zip(rule_tr | (p_cv >= t), y)))["f2"], t) for t in np.unique(p_cv))
    cut = best[1]
    m = T.model().fit(tr[COLS], y)

    te = N.test_cases()[["case_number", "area", "outcome", "json_file"]].copy()
    card = S.cards("test")
    te = S.card_features(te, card)
    te["is_uv"] = (te.area == "UV/MV").astype(int)
    te["iv_not_dismissed"] = ((te.area == "IV") & (te.outcome != "dismissed")).astype(int)
    j = {}
    for line in open(os.path.join(KB, "judge_test.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        j[r["case_number"]] = {**(r["output"] or {}), "references": r["references"]}
    te["own_legal_point"] = te.case_number.map(lambda c: int(bool(j.get(c, {}).get("own_legal_point_bool"))))
    for v in T.VERDICTS:
        te[f"v_{v}"] = te.case_number.map(lambda c, v=v: int(j.get(c, {}).get("verdict") == v))
    te["score"] = m.predict_proba(te[COLS])[:, 1]
    te["rule_flag"] = (te.is_uv == 1) | (te.iv_not_dismissed == 1)
    te["model_flag"] = te.score >= cut
    te["relevant"] = te.rule_flag | te.model_flag
    te["verdict"] = te.case_number.map(lambda c: j.get(c, {}).get("verdict"))
    te["judge_reason"] = te.case_number.map(lambda c: j.get(c, {}).get("reason"))
    te["closest_suva_pick"] = te.case_number.map(lambda c: (j.get(c, {}).get("references") or [None])[0])
    te["court_action"] = te.case_number.map(lambda c: card.get(c, {}).get("court_action"))
    te["legal_question"] = te.case_number.map(lambda c: card.get(c, {}).get("legal_question"))
    te["rule_stated"] = te.case_number.map(lambda c: card.get(c, {}).get("rule_stated"))
    out = te.sort_values("score", ascending=False).reset_index(drop=True)
    out.insert(0, "rank", out.index + 1)
    keep = ["rank", "case_number", "area", "outcome", "score", "relevant", "rule_flag", "model_flag", "verdict",
            "court_action", "closest_suva_pick", "legal_question", "rule_stated", "judge_reason", "json_file"]
    out[keep].to_csv(os.path.join(KB, "q2_2026_final.csv"), index=False)

    w = dict(zip(COLS, m.named_steps["logisticregression"].coef_[0]))
    L = ["# Q2/2026 result: rules + legal-point cards + Apertus judge", "",
         f"Fitted on all 220 labelled rulings (59 picks). Cut-off {cut:.3f} (cross-validated F2 of the union list on the 220: {best[0]:.3f}).",
         "", "Weights (standardised): " + ", ".join(f"`{c}` {v:+.2f}" for c, v in sorted(w.items(), key=lambda x: -abs(x[1]))), "",
         f"**{int(out.relevant.sum())} of {len(out)} flagged relevant** (rule {int(out.rule_flag.sum())}, model {int(out.model_flag.sum())}, "
         f"model-only additions {int((out.model_flag & ~out.rule_flag).sum())}).", "",
         "| flagged | UV/MV | IV |", "|---|---:|---:|",
         f"| yes | {int((out.relevant & (out.area == 'UV/MV')).sum())} | {int((out.relevant & (out.area == 'IV')).sum())} |",
         f"| no | {int((~out.relevant & (out.area == 'UV/MV')).sum())} | {int((~out.relevant & (out.area == 'IV')).sum())} |", "",
         "Judge verdicts: " + ", ".join(f"{k} {v}" for k, v in out.verdict.fillna("unparsed").value_counts().items()), "",
         "## Top 30", "", "| # | case | area | score | verdict | court action | closest Suva pick | legal question |",
         "|---:|---|---|---:|---|---|---|---|"]
    for r in out.head(30).itertuples():
        L.append(f"| {r.rank} | {r.case_number} | {r.area} | {r.score:.2f} | {r.verdict} | {r.court_action} | "
                 f"{r.closest_suva_pick} | {str(r.legal_question)[:120]} |")
    open(REPORT, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
