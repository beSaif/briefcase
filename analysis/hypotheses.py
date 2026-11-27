"""Test H1–H8 on the fully labelled window (decisions dated 2025-10-01 … 2026-03-31, positives = xlsx).

Prints rate tables with Wilson 95% CIs and writes analysis/output/hypotheses.md (raw tables)
plus analysis/output/hard_negatives.csv and analysis/output/gate_misses.csv.
Run: uv run --no-project --with pandas python analysis/hypotheses.py
"""
import math
import os

import pandas as pd

from common import OUT

UV_AREA = r"Unfall|accidents?|infortuni|Militär|militaire|militare"
IV_AREA = r"Invaliden|invalidité|invalidità"

out_lines = []


def emit(s=""):
    print(s)
    out_lines.append(s)


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p, max(0, c - h), min(1, c + h)


def rate_table(df, col, title, y="in_xlsx"):
    g = df.groupby(col, dropna=False)[y].agg(["sum", "count"]).sort_values("count", ascending=False)
    emit(f"\n### {title}  (`{col}`)\n")
    emit("| value | positives | n | rate | 95% CI |")
    emit("|---|---:|---:|---:|---|")
    for v, r in g.iterrows():
        p, lo, hi = wilson(r["sum"], r["count"])
        emit(f"| {v} | {int(r['sum'])} | {int(r['count'])} | {p:.0%} | {lo:.0%}–{hi:.0%} |")


def main():
    f = pd.read_csv(os.path.join(OUT, "features.csv"))
    f["uv_area"] = f.subject_area.fillna("").str.contains(UV_AREA, case=False)
    f["iv_area"] = f.subject_area.fillna("").str.contains(IV_AREA, case=False)
    f["social_chamber"] = f.chamber.isin(["8C", "9C"])
    f["procedural"] = f.outcome.isin(["inadmissible", "written_off"]) | (f.judges.fillna(3) <= 1)
    f["len_bin"] = pd.cut(f.chars, [0, 8000, 12000, 18000, 25000, 1e7], labels=["<8k", "8–12k", "12–18k", "18–25k", ">25k"])
    f["five_judges"] = f.judges.fillna(0) >= 5
    f["any_insurer_party"] = f.suva_party | f.other_uvg_party
    f["uv_law_bin"] = pd.cut(f.n_uv_law, [-1, 0, 5, 20, 1e6], labels=["0", "1–5", "6–20", ">20"])
    W = f[f.in_window]
    emit(f"# Phase A hypothesis tables\n\nWindow: decisions dated 2025-10-01 … 2026-03-31 → {len(W)} decisions, "
         f"{int(W.in_xlsx.sum())} xlsx positives. Positive = listed in Suva's xlsx.")

    # H1 gate
    rate_table(W, "chamber", "H1a chamber (all chambers)")
    S = W[W.social_chamber]
    rate_table(S, "subject_area", "H1b subject area within 8C/9C")

    # H2 procedural, H3 length — within UV area
    UV = S[S.uv_area]
    rate_table(UV, "outcome", "H2 outcome within UV/MV area")
    rate_table(UV, "procedural", "H2 procedural (inadmissible / written off / single judge) within UV/MV")
    rate_table(UV, "len_bin", "H3 length within UV/MV")
    SUB = UV[~UV.procedural]
    emit(f"\nSubstantive UV/MV cases (not procedural): {len(SUB)}, positives {int(SUB.in_xlsx.sum())} "
         f"({SUB.in_xlsx.mean():.0%}).")
    rate_table(SUB, "suva_party", "H4a Suva is a party (substantive UV)")
    rate_table(SUB, "other_uvg_party", "H4b other UVG insurer is a party (substantive UV)")
    rate_table(SUB, "outcome", "H5 outcome (substantive UV)")
    rate_table(SUB, "novelty", "H6a novelty phrase in considerations (substantive UV)")
    rate_table(SUB, "five_judges", "H6b five-judge panel (substantive UV)")
    rate_table(SUB, "starred", "H6c BGE star (substantive UV)")
    rate_table(SUB, "language", "language (substantive UV)")
    rate_table(SUB, "len_bin", "H3 length (substantive UV)")
    rate_table(SUB, "subtopic", "H7 title sub-topic (substantive UV)")
    emit("\n### H7 topic mentions in considerations, substantive UV: mean count positives vs negatives\n")
    emit("| topic | mean pos | mean neg | share pos>0 | share neg>0 |")
    emit("|---|---:|---:|---:|---:|")
    for c in [c for c in f.columns if c.startswith("t_")]:
        p, n = SUB[SUB.in_xlsx][c], SUB[~SUB.in_xlsx][c]
        emit(f"| {c[2:]} | {p.mean():.1f} | {n.mean():.1f} | {(p > 0).mean():.0%} | {(n > 0).mean():.0%} |")

    # H8 IV
    IV = S[S.iv_area]
    rate_table(IV, "chamber", "H8a IV area by chamber")
    rate_table(IV, "procedural", "H8b IV procedural")
    IVS = IV[~IV.procedural]
    rate_table(IVS, "subtopic", "H8c IV sub-topic (substantive)")
    emit("\n### H8d IV topic mentions, substantive IV: positives vs negatives\n")
    emit("| topic | mean pos | mean neg | share pos>0 | share neg>0 |")
    emit("|---|---:|---:|---:|---:|")
    for c in [c for c in f.columns if c.startswith("t_")]:
        p, n = IVS[IVS.in_xlsx][c], IVS[~IVS.in_xlsx][c]
        emit(f"| {c[2:]} | {p.mean():.1f} | {n.mean():.1f} | {(p > 0).mean():.0%} | {(n > 0).mean():.0%} |")
    rate_table(IVS, "len_bin", "H8e IV length (substantive)")
    rate_table(IVS, "outcome", "H8f IV outcome (substantive)")

    # Prior Apertus relevance label + clusters
    rate_table(S[S.llm_relevance.notna()], "llm_relevance", "Prior Apertus 0–3 accident relevance (8C/9C, labelled subset)")
    cl = S[S.cluster.notna()].groupby(["cluster", "cluster_name"]).in_xlsx.agg(["sum", "count"])
    cl = cl[cl["sum"] > 0].sort_values("sum", ascending=False)
    emit("\n### Clusters holding positives (8C/9C, prior clustering)\n")
    emit("| cluster | name | positives | n |")
    emit("|---|---|---:|---:|")
    for (c, name), r in cl.iterrows():
        emit(f"| {int(c)} | {name} | {int(r['sum'])} | {int(r['count'])} |")

    # Candidate gates: recall on window positives AND on Q3 summary-only positives (independent check)
    emit("\n## Candidate rule gates\n")
    emit("| gate | kept (window) | recall xlsx | recall Q3 summary-only | precision |")
    emit("|---|---:|---:|---:|---:|")
    q3 = f[f.positive & ~f.in_xlsx]
    gates = {
        "G0 8C/9C": lambda d: d.social_chamber,
        "G1 8C/9C ∧ (UV ∨ IV area)": lambda d: d.social_chamber & (d.uv_area | d.iv_area),
        "G2 G1 ∧ not procedural": lambda d: d.social_chamber & (d.uv_area | d.iv_area) & ~d.procedural,
        "G3 G2 ∨ (UVG/Suva in text, any chamber, not procedural)": lambda d: (d.social_chamber & (d.uv_area | d.iv_area) & ~d.procedural)
        | (((d.n_uv_law > 0) | d.suva_text) & ~d.procedural),
        "G4 G2 ∧ (UV area ∨ chars ≥ 12k)": lambda d: d.social_chamber & ~d.procedural & (d.uv_area | (d.iv_area & (d.chars >= 12000))),
    }
    for name, g in gates.items():
        k = g(W)
        emit(f"| {name} | {int(k.sum())} | {W[k].in_xlsx.sum()}/{int(W.in_xlsx.sum())} | {g(q3).sum()}/{len(q3)} | "
             f"{W[k].in_xlsx.mean():.0%} |")

    g2 = gates["G2 G1 ∧ not procedural"]
    misses = pd.concat([W[W.in_xlsx & ~g2(W)], q3[~g2(q3)]])
    misses[["case_number", "chamber", "subject_area", "title", "outcome", "judges", "chars", "in_xlsx"]].to_csv(
        os.path.join(OUT, "gate_misses.csv"), index=False)
    emit("\nG2 misses: " + ", ".join(f"{r.case_number} ({r.subject_area}; {r.outcome}; {r.chars} chars)" for r in misses.itertuples()))

    # Hard negatives: substantive UV negatives that share a sub-topic with a positive
    pos_sub = set(SUB[SUB.in_xlsx].subtopic)
    hn = SUB[~SUB.in_xlsx & SUB.subtopic.isin(pos_sub)].copy()
    cols = ["case_number", "subtopic", "outcome", "chars", "suva_party", "other_uvg_party", "novelty", "n_bge", "llm_issue"]
    pd.concat([SUB[SUB.in_xlsx][cols].assign(label="POS"), hn[cols].assign(label="neg")]).sort_values(
        ["subtopic", "label"]).to_csv(os.path.join(OUT, "hard_negatives.csv"), index=False)
    emit(f"\nHard negatives written: {len(hn)} substantive UV negatives sharing a sub-topic with a positive.")

    with open(os.path.join(OUT, "hypotheses.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out_lines) + "\n")


if __name__ == "__main__":
    main()
