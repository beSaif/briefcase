"""Attach Suva's ground truth and the model's correctness to each GENERATION in Langfuse.

Why: in Prompts -> <prompt> -> Linked Generations (and Tracing -> Observations) a generation only shows the model
input/output. Suva's pick lives on the dataset item and the evaluator scores sit on separate evaluator observations,
so you cannot tell from the generation row whether the document was a Suva pick or whether the model got it right.

This script writes four scores onto the generation observation itself (idempotent: fixed score ids, so a re-run upserts):
  suva_pick         BOOLEAN      did Suva pick this ruling (ground truth from the dataset item)?
  model_decision    BOOLEAN      the model's yes/no (classify runs) or relevance >= 50 (score runs)
  gen_correct       BOOLEAN      model_decision == suva_pick
  gen_outcome_class CATEGORICAL  TP / FP / FN / TN against Suva's pick
Each has a comment with the case number and, for classify runs, the model's reason.

Run: uv run --no-project --with langfuse==5.2.0 --with openai==3.60.0 --with pandas \
       python analysis/llm_probe/annotate_generations.py [run_name ...]   (default: every non-smoke run)
"""
import base64
import glob
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import probe_common as C

C.load_env()

from langfuse import get_client  # noqa: E402

lf = get_client()
_AUTH = base64.b64encode(f"{os.environ['LANGFUSE_PUBLIC_KEY']}:{os.environ['LANGFUSE_SECRET_KEY']}".encode()).decode()


def _get(path):
    req = urllib.request.Request(os.environ["LANGFUSE_BASE_URL"].rstrip("/") + path, headers={"Authorization": "Basic " + _AUTH})
    return json.load(urllib.request.urlopen(req, timeout=30))


def generation_id(trace_id, wait_s=90):
    """Observation id of the (single) GENERATION in the trace. Ingestion is asynchronous, so retry for a while."""
    deadline = time.time() + wait_s
    while True:
        q = urllib.parse.urlencode({"traceId": trace_id, "type": "GENERATION", "limit": 5})
        data = _get(f"/api/public/v2/observations?{q}").get("data", [])
        if data:
            return data[0]["id"]
        if time.time() > deadline:
            return None
        time.sleep(3)


def judge(rec):
    """(model_decision, suva_pick, outcome) for one JSONL record, or None when the model gave no usable answer."""
    o = rec.get("output") or {}
    y = bool(rec["relevant"])
    if rec.get("mode") == "classify":
        d = o.get("decision_bool")
    else:
        try:
            d = float(o.get("relevance")) >= 50
        except (TypeError, ValueError):
            d = None
    if d is None:
        return None
    d = bool(d)
    return d, y, {(True, True): "TP", (True, False): "FP", (False, True): "FN", (False, False): "TN"}[(d, y)]


def annotate(path, wait_s=90):
    run = os.path.basename(path)[: -len(".jsonl")]
    done = skipped = 0
    for line in open(path, encoding="utf-8"):
        rec = json.loads(line)
        j = judge(rec)
        if j is None or not rec.get("trace_id"):
            skipped += 1
            continue
        d, y, outcome = j
        gid = generation_id(rec["trace_id"], wait_s)
        if gid is None:
            skipped += 1
            continue
        o = rec.get("output") or {}
        why = str(o.get("reason") or o.get("reasoning") or "")[:300]
        base = f"{run} | {rec['case_number']} | Suva picked: {y} | model: {d}" + (f" | {why}" if why else "")
        kw = dict(trace_id=rec["trace_id"], observation_id=gid)
        lf.create_score(name="suva_pick", value=y, data_type="BOOLEAN", score_id=f"{gid}-suva_pick", comment=base, **kw)
        lf.create_score(name="model_decision", value=d, data_type="BOOLEAN", score_id=f"{gid}-model_decision", comment=base, **kw)
        lf.create_score(name="gen_correct", value=(d == y), data_type="BOOLEAN", score_id=f"{gid}-gen_correct", comment=base, **kw)
        lf.create_score(name="gen_outcome_class", value=outcome, data_type="CATEGORICAL", score_id=f"{gid}-gen_outcome", comment=base, **kw)
        done += 1
    lf.flush()
    print(f"{run}: annotated {done} generations, skipped {skipped}")


def main():
    names = sys.argv[1:]
    paths = [os.path.join(C.PROBE_OUT, n + ".jsonl") for n in names] if names else \
        sorted(p for p in glob.glob(os.path.join(C.PROBE_OUT, "*.jsonl")) if "smoke" not in p)
    for p in paths:
        annotate(p)


if __name__ == "__main__":
    main()
