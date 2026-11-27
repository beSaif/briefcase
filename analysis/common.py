"""Shared paths and loaders for the Phase A analysis scripts."""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
JUDG = os.path.join(ROOT, "judgements")
OUT = os.path.join(ROOT, "analysis", "output")
RELEVANT = os.path.join(ROOT, "analysis", "relevant")
# Apertus labels + clusters from the earlier exploration run (explore/output is git-ignored, local only).
# In a worktree, explore/prior_output can be a symlink to the main checkout's explore/output.
PRIOR = next((p for p in (os.path.join(ROOT, "explore", "prior_output"), os.path.join(ROOT, "explore", "output"))
              if os.path.exists(os.path.join(p, "llm_labels.jsonl"))), os.path.join(ROOT, "explore", "output"))
os.makedirs(OUT, exist_ok=True)

CASE_RE = re.compile(r"\b(\d{1,2}[A-Z])_(\d{1,4})/(\d{4})\b")

# Labelled window: the xlsx quarters 2025 Q4 + 2026 Q1 (see labels.py for how the quarter is defined)
WINDOW = ("2025-10-01", "2026-03-31")


def iter_decisions(split="train", chambers=None):
    for f in glob.glob(os.path.join(DATA, split, "decisions", "*.json")):
        with open(f, encoding="utf-8") as fh:
            d = json.load(fh)
        ix = d["index"]
        if isinstance(ix, str):  # defensive: some dumps store dicts as repr strings
            import ast
            ix = ast.literal_eval(ix)
            d["index"] = ix
        if chambers and ix.get("chamber") not in chambers:
            continue
        yield d


def load_labels():
    import pandas as pd
    return pd.read_csv(os.path.join(OUT, "labels.csv"))
