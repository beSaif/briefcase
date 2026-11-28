"""Evaluate "area prior + LLM tie-breaker" (classify v2-p4): every UV/MV ruling is flagged, IV rulings by the IV filter.

Time-honest: which IV levels to keep is chosen on 2025 Q4 (contrast-example cases excluded), then applied to 2026 Q1.
A level is kept when its Q4 pick rate exceeds F2/5 of the list without it: under F2 a flagged pick adds 5 to the
numerator and 1 to the denominator, a flagged non-pick adds 1 to the denominator, so a group is worth adding
exactly when 5 × its pick rate > the current F2.
Writes analysis/output/llm_iv_filter_report.md.
Run: uv run --no-project --with pandas python analysis/llm_probe/iv_eval.py
"""
import json
import os

import probe_common as C
from iv_prompts import ANCHOR_CASES, LEVELS
from probe_common import classification_metrics

RUN = os.path.join(C.PROBE_OUT, "apertus-v1-5-70b-classify-v2-p4-iv.jsonl")
OLD = {"v1": "apertus-v1-5-70b-classify-v1.jsonl", "v2": "apertus-v1-5-70b-classify-v2.jsonl"}
REPORT = os.path.join(C.OUT, "llm_iv_filter_report.md")
L = []


def emit(s=""):
    print(s)
    L.append(s)


def f2(rows):
    return classification_metrics(rows)


def fmt(m):
    return f"F2 **{m['f2']:.3f}** · precision {m['precision']:.2f} · recall {m['recall']:.2f} · flagged {m['tp'] + m['fp']}"


def main():
    g = C.gated_train().set_index("case_number")
    lv = {}
    for line in open(RUN, encoding="utf-8"):
        r = json.loads(line)
        lv[r["case_number"]] = (r["output"] or {}).get("level")
    g["level"] = [lv.get(c) for c in g.index]
    g["y"] = g.positive.astype(bool)
    iv = g[g.area == "IV"]
    emit("# Area prior + LLM tie-breaker (classify v2-p4, IV rulings only)")
    emit("")
    emit(f"IV rulings graded: {iv.level.notna().sum()} of {len(iv)}. Every UV/MV ruling is flagged without an LLM call.")
    emit("")
    emit("## 1. Pick rate per level (is the grade meaningful?)")
    emit("")
    emit("| level | Q4 picked / n | Q1 picked / n |")
    emit("|---|---|---|")
    q4 = iv[(iv.quarter == "2025 Q4") & ~iv.index.isin(ANCHOR_CASES)]
    q1 = iv[iv.quarter == "2026 Q1"]
    for level in LEVELS + (None,):
        a = q4[q4.level == level] if level else q4[q4.level.isna()]
        b = q1[q1.level == level] if level else q1[q1.level.isna()]
        if len(a) + len(b) == 0:
            continue
        emit(f"| {level or 'unparsed'} | {a.y.sum()} / {len(a)} ({a.y.mean() if len(a) else 0:.0%}) | "
             f"{b.y.sum()} / {len(b)} ({b.y.mean() if len(b) else 0:.0%}) |")
    emit(f"| all IV | {q4.y.sum()} / {len(q4)} ({q4.y.mean():.0%}) | {q1.y.sum()} / {len(q1)} ({q1.y.mean():.0%}) |")

    # choose kept levels on Q4: greedily add levels in order of Q4 pick rate while 5 × rate > current F2
    g4 = g[(g.quarter == "2025 Q4") & ~g.index.isin(ANCHOR_CASES)]
    keep, base = [], g4.area == "UV/MV"
    rates = sorted(((q4[q4.level == l].y.mean(), l) for l in LEVELS if (q4.level == l).any()), reverse=True)
    for rate, l in rates:
        cur = f2(list(zip(base | g4.level.isin(keep), g4.y)))["f2"]
        if 5 * rate > cur:
            keep.append(l)
    emit("")
    emit(f"Levels kept (chosen on Q4): **{', '.join(keep) or 'none'}**.")

    def lists(df):
        uv = df.area == "UV/MV"
        return {
            "rule: UV/MV on the merits + IV not dismissed": uv | (df.outcome != "dismissed"),
            "UV/MV only": uv,
            "everything": uv | True,
            "classify v1 on IV (UV/MV all flagged)": None,
            "classify v2 on IV (UV/MV all flagged)": None,
            f"**v2-p4: UV/MV + IV levels {'+'.join(keep)}**": uv | df.level.isin(keep),
            f"v2-p4 and rule: UV/MV + IV (levels {'+'.join(keep)} or not dismissed)": uv | df.level.isin(keep) | (df.outcome != "dismissed"),
            "ceiling: UV/MV + IV picks only": uv | df.y,
        }

    old = {}
    for k, fn in OLD.items():
        for line in open(os.path.join(C.PROBE_OUT, fn), encoding="utf-8"):
            r = json.loads(line)
            old.setdefault(k, {})[r["case_number"]] = bool((r["output"] or {}).get("decision_bool"))
    emit("")
    emit("## 2. The whole list on Q1 2026 (never used for choosing)")
    emit("")
    for split, df in (("2026 Q1", g[g.quarter == "2026 Q1"]), ("both quarters (Q4 partly used for choosing)", g)):
        emit(f"### {split}: {len(df)} rulings, {df.y.sum()} picks")
        emit("")
        emit("| list | F2 | precision | recall | flagged |")
        emit("|---|---:|---:|---:|---:|")
        for name, mask in lists(df).items():
            if mask is None:
                k = "v1" if "v1" in name else "v2"
                mask = (df.area == "UV/MV") | df.index.map(lambda c: old[k].get(c, False)).astype(bool)
            m = f2(list(zip(mask, df.y)))
            emit(f"| {name} | {m['f2']:.3f} | {m['precision']:.2f} | {m['recall']:.2f} | {m['tp'] + m['fp']} |")
        emit("")
    with open(REPORT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"→ {REPORT}")


if __name__ == "__main__":
    main()
