"""Evidence for 07_final_flow_and_q2_result.md ("What the cards change in Q2"): the Q2/2026 score with and without
the card fields. Distinct score values among the 30 UV rulings, the top-30 overlap, and the UV rulings the judge
called "applied", which only the cards can order.
Reads the relevance pack outputs (analysis/relevance_pack/output/).
Run from the repo root: uv run --no-project --with pandas --with scikit-learn python -W ignore \
  analysis/relevance_learning/evidence/cards_effect_q2.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "relevance_pack"))

import step4_score as S  # noqa: E402

tr, te = S.features("train"), S.features("test")
y = tr.y.values.astype(bool)
for name, cols in (("with cards", S.RULES + S.CARD + S.JUDGE), ("without cards", S.RULES + S.JUDGE)):
    te[name] = S.model().fit(tr[cols], y).predict_proba(te[cols])[:, 1]
uv = te[te.area == "UV/MV"]
print("distinct score values among the 30 UV rulings: with cards", uv["with cards"].round(3).nunique(),
      "| without cards", uv["without cards"].round(3).nunique())
t1 = set(te.nlargest(30, "with cards").case_number)
t2 = set(te.nlargest(30, "without cards").case_number)
print("top-30 overlap:", len(t1 & t2), "| enter the top 30 with cards:", sorted(t1 - t2), "| leave:", sorted(t2 - t1))
print("\nUV rulings the judge called 'applied': ordered only by the card")
for r in uv[uv.v_applied == 1].sort_values("with cards", ascending=False).itertuples():
    print(f"  {r.case_number:12s} with {uv.loc[r.Index, 'with cards']:.2f}  without {uv.loc[r.Index, 'without cards']:.2f}"
          f"  court_action={r.court_action}  review={r.standard_of_review}")
