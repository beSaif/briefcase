"""Compare probe runs (local JSONL copies of the Langfuse runs).

Score runs → analysis/output/llm_probe_report.md; classify runs → analysis/output/llm_classify_report.md.

Run: uv run --no-project --with pandas python analysis/llm_probe/analyse.py [run_name ...]
     (default: every *.jsonl in analysis/output/llm_probe/ that is not a smoke run)
"""
import glob
import json
import os
import sys

import pandas as pd

import probe_common as C
from probe_common import auc, best_f2, classification_metrics  # same metric code as the Langfuse run evaluators

REPORT = os.path.join(C.OUT, "llm_probe_report.md")


def load(path):
    rows = []
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        o, m = r["output"] or {}, r["metadata"] or {}
        try:
            rel = float(o.get("relevance"))
        except (TypeError, ValueError):
            rel = None
        rows.append(dict(case_number=r["case_number"], y=bool(r["relevant"]), relevance=rel, parse_ok=bool(o.get("parse_ok")),
                         issue_type=o.get("issue_type"), reach=o.get("reach"), transferable=o.get("transferable_to_uv"),
                         principle_none=str(o.get("principle", "")).strip().upper() in ("NONE", "KEINER", "AUCUN", ""),
                         reasoning=o.get("reasoning"), prompt_lang=o.get("prompt_lang"),
                         area=m.get("area"), quarter=m.get("quarter"), outcome=m.get("outcome"),
                         mode=r.get("mode", "score"), decision=o.get("decision_bool"), reason=o.get("reason"),
                         confidence=o.get("confidence"), reasons_for=o.get("reasons_for"), reasons_against=o.get("reasons_against")))
    return pd.DataFrame(rows)


def run_mode(path):
    with open(path, encoding="utf-8") as fh:
        return json.loads(fh.readline()).get("mode", "score")


def _bullets(x):
    return "; ".join(map(str, x)) if isinstance(x, list) and x else "–"


def classify_report(runs, score_runs):
    """Confusion matrix, metrics vs. baselines, and every miss with the model's own reasons."""
    any_df = next(iter(runs.values()))
    L = ["# Apertus yes/no classification: gated train set (H2, 220 cases, 59 Suva picks)", "",
         "Baselines on the same cases:",
         f"- rules only (UV substantive + IV not dismissed): {rules_baseline(any_df)}"]
    for name, sdf in score_runs.items():
        ok = sdf[sdf.relevance.notna()]
        f2, t, p, r = best_f2(list(zip(ok.relevance, ok.y)))
        L.append(f"- score run `{name}` at its best threshold (≥{t:g}): F2 {f2:.3f} (P {p:.2f}, R {r:.2f}); "
                 "note the threshold was chosen on these same cases")
    L += ["", "## Headline metrics", "", "| metric | " + " | ".join(runs) + " |", "|---|" + "---|" * len(runs)]
    ms = {}
    for name, df in runs.items():
        ok = df[df.decision.notna()]
        m = classification_metrics(list(zip(ok.decision.astype(bool), ok.y)))
        sub = {a: classification_metrics(list(zip(ok[ok.area == a].decision.astype(bool), ok[ok.area == a].y))) for a in ("UV/MV", "IV")}
        ms[name] = {"parsed": f"{len(ok)}/{len(df)}", "TP / FP / FN / TN": f"{m['tp']} / {m['fp']} / {m['fn']} / {m['tn']}",
                    "recall": f"{m['recall']:.2f}", "precision": f"{m['precision']:.2f}", "F2": f"{m['f2']:.3f}",
                    "accuracy": f"{m['accuracy']:.2f}", "predicted yes": m["tp"] + m["fp"],
                    "recall UV": f"{sub['UV/MV']['recall']:.2f}", "precision UV": f"{sub['UV/MV']['precision']:.2f}",
                    "recall IV": f"{sub['IV']['recall']:.2f}", "precision IV": f"{sub['IV']['precision']:.2f}"}
    for key in next(iter(ms.values())):
        L.append(f"| {key} | " + " | ".join(str(m[key]) for m in ms.values()) + " |")

    for name, df in runs.items():
        ok = df[df.decision.notna()].copy()
        ok["decision"] = ok.decision.astype(bool)
        L += ["", f"## {name}", "", "### Yes rate by the model's own issue type and confidence", "",
              "| issue_type | yes | n | Suva picked |", "|---|---:|---:|---:|"]
        for k, g in ok.groupby("issue_type", dropna=False):
            L.append(f"| {k} | {int(g.decision.sum())} | {len(g)} | {int(g.y.sum())} |")
        L += ["", "| confidence | yes | n | correct |", "|---|---:|---:|---:|"]
        for k, g in ok.groupby("confidence", dropna=False):
            L.append(f"| {k} | {int(g.decision.sum())} | {len(g)} | {int((g.decision == g.y).sum())} |")
        fn = ok[~ok.decision & ok.y]
        L += ["", f"### False negatives: Suva picked, model said no ({len(fn)})", ""]
        for r in fn.itertuples():
            L.append(f"- **{r.case_number}** ({r.area}, {r.prompt_lang}, {r.confidence}): {r.reason}  \n"
                     f"  against: {_bullets(r.reasons_against)}  \n  for: {_bullets(r.reasons_for)}")
        fp = ok[ok.decision & ~ok.y]
        L += ["", f"### False positives: model said yes, Suva didn't pick ({len(fp)})", ""]
        for area, g in fp.groupby("area"):
            L.append(f"**{area}** ({len(g)})")
            for r in g.itertuples():
                L.append(f"- {r.case_number} ({r.prompt_lang}, {r.confidence}): {r.reason}")
        bad = df[df.decision.isna()].case_number.tolist()
        L += ["", f"Unparsed or no decision: {', '.join(bad) if bad else 'none'}"]

    path = os.path.join(C.OUT, "llm_classify_report.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L[: L.index("## Headline metrics") + 3 + len(next(iter(ms.values())))]))
    print(f"→ {path}")


def metrics(df):
    ok = df[df.relevance.notna()]
    pairs = list(zip(ok.relevance, ok.y))
    f2, t, p, r = best_f2(pairs)
    n_pos = int(ok.y.sum())
    top = ok.sort_values("relevance", ascending=False).head(n_pos)

    def sub(mask):
        v = auc(list(zip(ok[mask].relevance, ok[mask].y)))
        return "–" if v is None else f"{v:.3f}"

    return {"n": len(df), "parse_rate": f"{df.parse_ok.mean():.0%}", "AUC": f"{auc(pairs):.3f}",
            "best F2": f"{f2:.3f} (≥{t:g}: P {p:.2f}, R {r:.2f})", f"recall@top{n_pos}": f"{top.y.mean():.2f}",
            "AUC Q4/25": sub(ok.quarter == "2025 Q4"), "AUC Q1/26": sub(ok.quarter == "2026 Q1"),
            "AUC UV": sub(ok.area == "UV/MV"), "AUC IV": sub(ok.area == "IV"),
            "AUC DE prompt": sub(ok.prompt_lang == "de"), "AUC FR prompt": sub(ok.prompt_lang == "fr")}


def rules_baseline(df):
    """UV substantive + IV substantive not dismissed (theory.md §4)."""
    pred = (df.area == "UV/MV") | (df.outcome != "dismissed")
    tp = int((pred & df.y).sum())
    p, r = tp / pred.sum(), tp / df.y.sum()
    return f"F2 {5 * p * r / (4 * p + r):.3f} (P {p:.2f}, R {r:.2f}, {int(pred.sum())} predicted)"


def rate(df, col):
    g = df.groupby(col, dropna=False).y.agg(["sum", "count"])
    return "\n".join(f"| {k} | {int(v['sum'])} | {int(v['count'])} | {v['sum'] / v['count']:.0%} |" for k, v in g.iterrows())


def main(names):
    paths = [os.path.join(C.PROBE_OUT, f"{n}.jsonl") for n in names] if names else \
        [p for p in sorted(glob.glob(os.path.join(C.PROBE_OUT, "*.jsonl"))) if "-smoke" not in p]
    if not paths:
        sys.exit("no run files found in " + C.PROBE_OUT)
    all_runs = {os.path.basename(p)[:-6]: (run_mode(p), load(p)) for p in paths}
    runs = {k: df for k, (mode, df) in all_runs.items() if mode == "score"}
    classify_runs = {k: df for k, (mode, df) in all_runs.items() if mode == "classify"}
    if classify_runs:
        classify_report(classify_runs, runs)
    if runs:
        score_report(runs)


def score_report(runs):
    any_df = next(iter(runs.values()))
    L = ["# Apertus 70B relevance probe: gated train set (H2, 220 cases, 59 Suva picks)", "",
         f"Rules-only baseline on the same cases: {rules_baseline(any_df)}.", "",
         "## Headline metrics", "", "| metric | " + " | ".join(runs) + " |", "|---|" + "---|" * len(runs)]
    ms = {k: metrics(v) for k, v in runs.items()}
    for key in next(iter(ms.values())):
        L.append(f"| {key} | " + " | ".join(str(m[key]) for m in ms.values()) + " |")

    for name, df in runs.items():
        L += ["", f"## {name}", "", "### Does the model's issue type track Suva's picks?", "",
              "| issue_type | picked | n | rate |", "|---|---:|---:|---:|", rate(df, "issue_type"),
              "", "### Reach (applies beyond the case?)", "", "| reach | picked | n | rate |", "|---|---:|---:|---:|", rate(df, "reach"),
              "", "### IV cases: transferable to UV?", "", "| transferable_to_uv | picked | n | rate |", "|---|---:|---:|---:|",
              rate(df[df.area == "IV"], "transferable"),
              "", "### Worst misses (Suva picked, lowest relevance)", ""]
        for r in df[df.y].sort_values("relevance").head(10).itertuples():
            L.append(f"- **{r.case_number}** ({r.area}, {r.prompt_lang}) relevance {r.relevance}: {r.reasoning}")
        L += ["", "### Highest-scored non-picks", ""]
        for r in df[~df.y].sort_values("relevance", ascending=False).head(10).itertuples():
            L.append(f"- **{r.case_number}** ({r.area}, {r.prompt_lang}) relevance {r.relevance}: {r.reasoning}")
        bad = df[~df.parse_ok].case_number.tolist()
        L += ["", f"Unparsed outputs: {', '.join(bad) if bad else 'none'}"]

    with open(REPORT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L[:8 + len(next(iter(ms.values())))]))
    print(f"→ {REPORT}")


if __name__ == "__main__":
    main(sys.argv[1:])
