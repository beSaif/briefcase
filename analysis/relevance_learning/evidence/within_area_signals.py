"""Evidence for 02_gate_and_rules.md and the README (§2): which metadata separates picks INSIDE an area?
Pick rate by Suva-as-party, outcome, quarter, language and subtopic, plus a per-feature AUC within UV and within IV
(e.g. Suva as a party: 64% vs 58% within UV; ruling length: AUC 0.70 within UV; nothing else above about 0.6).
Reads analysis/output/features.csv and the classify-v1 run (for the case list and metadata).
Run from the repo root: uv run --no-project --with pandas python analysis/relevance_learning/evidence/within_area_signals.py
"""
import json

import pandas as pd

R = [json.loads(line) for line in open("analysis/output/llm_probe/apertus-v1-5-70b-classify-v1.jsonl")]
df = pd.DataFrame([{**r["metadata"], "y": r["relevant"], "case": r["case_number"]} for r in R])
f = pd.read_csv("analysis/output/features.csv")
df = df.merge(f, left_on="case", right_on="case_number", how="left", suffixes=("", "_f"))


def auc(x, y):
    P = [a for a, b in zip(x, y) if b]
    N = [a for a, b in zip(x, y) if not b]
    return sum((p > n) + .5 * (p == n) for p in P for n in N) / len(P) / len(N)


for a in ["UV/MV", "IV"]:
    s = df[df.area == a]
    print(f"\n== {a}: {len(s)} cases, {s.y.sum()} picks ({s.y.mean():.0%})")
    for col in ["suva_party", "outcome", "quarter", "language"]:
        print(s.groupby(col).y.agg(["sum", "count", "mean"]).round(2).to_string())
    st = s.assign(t=s.subtopic.fillna("").str.split(";").str[0].str.strip()).groupby("t").y.agg(["sum", "count", "mean"])
    print(st[st["count"] >= 3].sort_values("count", ascending=False).round(2).to_string())

print("\nfeature AUC within area")
cols = ["starred", "chars", "judges", "suva_party", "other_uvg_party", "n_uv_law", "n_iv_law", "n_atsg", "n_bge", "novelty",
        "publication_marker", "llm_relevance", "t_kausalitaet", "t_unfallbegriff", "t_rente_invaliditaet",
        "t_einkommensvergleich", "t_integritaet", "t_gutachten", "t_heilbehandlung_taggeld", "t_kuerzung_regress",
        "t_fact_review", "t_interpretation"]
for c in cols:
    out = []
    for a in ["UV/MV", "IV"]:
        s = df[df.area == a]
        out.append(f"{auc(list(pd.to_numeric(s[c], errors='coerce').fillna(0)), list(s.y)):.2f}")
    print(f"{c:28s} UV {out[0]}  IV {out[1]}")
