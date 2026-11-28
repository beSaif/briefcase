"""Shared setup for the Apertus relevance probe: .env loading, the gated train set, decision loading.

Import this module BEFORE importing langfuse, so the Langfuse SDK sees the credentials from .env.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # analysis/ → common.py

from common import DATA, OUT, ROOT  # noqa: E402

PROBE_OUT = os.path.join(OUT, "llm_probe")
os.makedirs(PROBE_OUT, exist_ok=True)

DATASET = "suva-triage-train-h2"
PROMPT_NAMES = {"de": "suva-triage-relevance-de", "fr": "suva-triage-relevance-fr"}
CLASSIFY_PROMPT_NAMES = {"de": "suva-triage-classify-de", "fr": "suva-triage-classify-fr"}
CLASSIFY_V2_PROMPT_NAMES = {"de": "suva-triage-classify-v2-de", "fr": "suva-triage-classify-v2-fr"}
JUDGE_PROMPT_NAMES = {"de": "suva-triage-judge-de", "fr": "suva-triage-judge-fr"}
IV_PROMPT_NAMES = {"de": "suva-triage-iv-filter-de", "fr": "suva-triage-iv-filter-fr"}  # classify v2-p4, IV only
IV_YN_PROMPT_NAMES = {"de": "suva-triage-iv-yesno-de", "fr": "suva-triage-iv-yesno-fr"}  # v2-p4-logprob
JUDGE_INPUTS = os.path.join(OUT, "nn_train", "judge_inputs.json")  # built by analysis/nn/judge_prepare.py
PROMPT_LABEL = "latest"


def load_env():
    """Read KEY=value lines from the project .env into os.environ (existing env vars win)."""
    path = os.path.join(ROOT, ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    if os.environ.get("LANGFUSE_BASE_URL") and not os.environ.get("LANGFUSE_HOST"):
        os.environ["LANGFUSE_HOST"] = os.environ["LANGFUSE_BASE_URL"]
    missing = [k for k in ("LANGFUSE_BASE_URL", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "KEERA_ENDPOINT", "CSCS_API_KEY")
               if not os.environ.get(k)]
    if missing:
        sys.exit(f"missing in .env or environment: {', '.join(missing)}")


def gated_train():
    """The 220 train cases after the H2 gate, inside the fully labelled window (Oct 2025 – Mar 2026)."""
    import pandas as pd
    f = pd.read_csv(os.path.join(OUT, "features.csv"))
    uv = f.subject_area.fillna("").str.contains(r"Unfall|accidents?|infortuni|Militär|militaire|militare", case=False)
    iv = f.subject_area.fillna("").str.contains(r"Invaliden|invalidité|invalidità", case=False)
    procedural = f.outcome.isin(["inadmissible", "written_off"]) | (f.judges.fillna(3) <= 1)
    g = f[f.in_window & f.chamber.isin(["8C", "9C"]) & (uv | iv) & ~procedural].copy()
    g["area"] = ["UV/MV" if u else "IV" for u in uv[g.index]]
    g["quarter"] = g.decision_date.str[:4] + " Q" + ((g.decision_date.str[5:7].astype(int) - 1) // 3 + 1).astype(str)
    return g


def json_file_for(case_number, decision_date):
    """data/train/decisions/<dd-mm-yyyy>-<chamber>_<nr>-<year>.json"""
    y, m, d = decision_date.split("-")
    return f"{d}-{m}-{y}-{case_number.replace('/', '-')}.json"


def auc(rows):
    """ROC AUC from (score, label) pairs; ties count half. None if one class is missing."""
    pos = [s for s, y in rows if y]
    neg = [s for s, y in rows if not y]
    if not pos or not neg:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def best_f2(rows):
    """Threshold on the score that maximises F2. Returns (f2, threshold, precision, recall)."""
    best = (0.0, None, 0.0, 0.0)
    total_pos = sum(y for _, y in rows)
    for t in sorted({s for s, _ in rows}):
        tp = sum(1 for s, y in rows if s >= t and y)
        fp = sum(1 for s, y in rows if s >= t and not y)
        if tp == 0:
            continue
        p, r = tp / (tp + fp), tp / total_pos
        f2 = 5 * p * r / (4 * p + r)
        if f2 > best[0]:
            best = (f2, t, p, r)
    return best


def classification_metrics(rows):
    """(decision, label) pairs → dict with tp/fp/fn/tn, recall, precision, f2, accuracy."""
    tp = sum(1 for d, y in rows if d and y)
    fp = sum(1 for d, y in rows if d and not y)
    fn = sum(1 for d, y in rows if not d and y)
    tn = sum(1 for d, y in rows if not d and not y)
    rec = tp / (tp + fn) if tp + fn else 0.0
    prec = tp / (tp + fp) if tp + fp else 0.0
    f2 = 5 * prec * rec / (4 * prec + rec) if prec + rec else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "recall": rec, "precision": prec, "f2": f2,
            "accuracy": (tp + tn) / max(len(rows), 1)}


def load_decision(json_file):
    with open(os.path.join(DATA, "train", "decisions", json_file), encoding="utf-8") as fh:
        return json.load(fh)
