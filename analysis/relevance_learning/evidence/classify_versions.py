"""Evidence for 03_prompting_apertus.md §3.2: F2 / precision / recall of each yes/no prompt version, overall and
per area, plus "flag every UV ruling, the LLM decides IV only".
Reads analysis/output/llm_probe/apertus-v1-5-70b-classify-{v1,v2,v2-p2,v2-p3}.jsonl.
Run from the repo root: python3 analysis/relevance_learning/evidence/classify_versions.py
"""
import json

D = "analysis/output/llm_probe/"


def m(rows):
    tp = sum(d and y for d, y in rows)
    fp = sum(d and not y for d, y in rows)
    fn = sum((not d) and y for d, y in rows)
    p = tp / (tp + fp) if tp + fp else 0
    r = tp / (tp + fn) if tp + fn else 0
    f2 = 5 * p * r / (4 * p + r) if p + r else 0
    return f"F2 {f2:.3f} P {p:.2f} R {r:.2f} yes {tp + fp}"


for run in ["classify-v1", "classify-v2", "classify-v2-p2", "classify-v2-p3"]:
    R = [json.loads(line) for line in open(D + f"apertus-v1-5-70b-{run}.jsonl")]
    rows = [((r["output"] or {}).get("decision") == "yes", r["relevant"], r["metadata"]) for r in R]
    print(run, len(R), "all:", m([(d, y) for d, y, _ in rows]))
    for a in ["UV/MV", "IV"]:
        print("   ", a, m([(d, y) for d, y, md in rows if md["area"] == a]))
    print("    UV all flagged, IV by LLM:", m([(True if md["area"] == "UV/MV" else d, y) for d, y, md in rows]))
