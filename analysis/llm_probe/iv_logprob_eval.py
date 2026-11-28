"""Time-honest check of P(yes) on IV rulings (classify v2-p4-logprob): cut-off chosen on 2025 Q4 (without the
contrast-example cases), list = all UV/MV + IV with P(yes) >= cut-off, evaluated on 2026 Q1.
Run: uv run --no-project --with pandas python analysis/llm_probe/iv_logprob_eval.py
"""
import json
import os

import numpy as np

import probe_common as C
from iv_prompts import ANCHOR_CASES
from probe_common import auc, classification_metrics

RUN = os.path.join(C.PROBE_OUT, "apertus-v1-5-70b-classify-v2-p4-logprob.jsonl")
g = C.gated_train().set_index("case_number")
p = {json.loads(l)["case_number"]: json.loads(l)["output"].get("p_yes") for l in open(RUN, encoding="utf-8")}
g["p"], g["y"] = [p.get(c) for c in g.index], g.positive.astype(bool)
g["nd"] = g.outcome != "dismissed"
q4 = g[(g.quarter == "2025 Q4") & ~g.index.isin(ANCHOR_CASES)]
q1 = g[g.quarter == "2026 Q1"]
for name, df in (("Q4 without examples", q4), ("Q1", q1)):
    iv = df[df.area == "IV"]
    print(f"{name}: IV {len(iv)} rulings, {iv.y.sum()} picks · AUC P(yes) {auc(list(zip(iv.p, iv.y))):.3f} · "
          f"AUC 'not dismissed' {auc(list(zip(iv.nd, iv.y))):.3f} · said yes {int((iv.p >= .5).sum())} (picks {int(iv[iv.p >= .5].y.sum())})")


def lst(df, t, with_nd=False):
    m = (df.area == "UV/MV") | ((df.area == "IV") & (df.p >= t))
    return m | (df.nd if with_nd else False)


for with_nd in (False, True):
    best = max(((classification_metrics(list(zip(lst(q4, t, with_nd), q4.y)))["f2"], t)
                for t in np.unique(q4.p.dropna().tolist() + [1.01])))
    m = classification_metrics(list(zip(lst(q1, best[1], with_nd), q1.y)))
    tag = "UV/MV + IV(P>=t or not dismissed)" if with_nd else "UV/MV + IV(P>=t)"
    print(f"{tag}: cut-off {best[1]:.4f} (Q4 F2 {best[0]:.3f}) → Q1 F2 {m['f2']:.3f}, P {m['precision']:.2f}, "
          f"R {m['recall']:.2f}, flagged {m['tp'] + m['fp']}")
r = classification_metrics(list(zip((q1.area == "UV/MV") | q1.nd, q1.y)))
print(f"rule (UV/MV + IV not dismissed) → Q1 F2 {r['f2']:.3f}, flagged {r['tp'] + r['fp']}")
print("\nQ1 IV picks, P(yes):", sorted(round(x, 3) for x in q1[(q1.area == "IV") & q1.y].p))
