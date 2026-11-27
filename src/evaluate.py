"""Score a list of predicted relevant cases against Suva's labels.

Usage:
    uv run python src/evaluate.py predictions.txt

predictions.txt holds case numbers in any layout, e.g. "8C_691/2024, 9C_612/2025"
or one per line. Every case number found in the file counts as "predicted relevant".

Suva's labels:
  * judgements/BG_Urteile_2025_Q4_2026_Q1.xlsx: the complete list of relevant cases
    decided 1 Oct 2025 - 31 Mar 2026. Every other decision in that window is not relevant.
  * judgements/Export_*.html: example summaries, also relevant. The ones decided
    before October 2025 have no complete list around them, so they are only used
    for an extra recall check.

Precision, recall and F2 are computed on the Oct 2025 - Mar 2026 window only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JUDGEMENTS = ROOT / "judgements"
INDEX = ROOT / "data" / "train" / "index.jsonl"
WINDOW = ("2025-10-01", "2026-03-31")

CASE_RE = re.compile(r"\b\d{1,2}[A-Z]_\d+/\d{4}\b")  # also 12T_2/2025, 11Z_1/2025


def xlsx_cases() -> set[str]:
    import openpyxl

    ws = openpyxl.load_workbook(JUDGEMENTS / "BG_Urteile_2025_Q4_2026_Q1.xlsx", read_only=True).active
    cases = set()
    for row in ws.iter_rows(min_row=2, values_only=True):
        m = CASE_RE.search(str(row[1] or ""))
        if m:  # skips the cantonal decision and the malformed reference
            cases.add(m.group(0))
    return cases


def example_cases() -> set[str]:
    cases = set()
    for p in JUDGEMENTS.glob("Export_*.html"):
        m = CASE_RE.search(p.read_text(encoding="utf-8", errors="replace"))
        if m:
            cases.add(m.group(0))
    return cases


def decision_dates() -> dict[str, str]:
    with open(INDEX, encoding="utf-8") as f:
        return {r["case_number"]: r["decision_date"] for r in map(json.loads, f) if r.get("decision_date")}


def f_beta(precision: float, recall: float, beta: float = 2.0) -> float:
    b2 = beta * beta
    denom = b2 * precision + recall
    return (1 + b2) * precision * recall / denom if denom else 0.0


def evaluate(predicted: set[str]) -> dict:
    dates = decision_dates()
    in_window = {c for c, d in dates.items() if WINDOW[0] <= d <= WINDOW[1]}
    positives = (xlsx_cases() | example_cases()) & in_window
    early_examples = {c for c in example_cases() if c in dates and dates[c] < WINDOW[0]}

    pred = predicted & in_window
    hits = pred & positives
    precision = len(hits) / len(pred) if pred else 0.0
    recall = len(hits) / len(positives) if positives else 0.0
    return {
        "window": f"{WINDOW[0]} .. {WINDOW[1]} (decision date)",
        "decisions_in_window": len(in_window),
        "relevant_in_window": len(positives),
        "predicted_in_window": len(pred),
        "predicted_outside_window": len(predicted - in_window),
        "correct": len(hits),
        "recall": round(recall, 3),
        "precision": round(precision, 3),
        "f2": round(f_beta(precision, recall), 3),
        "missed": sorted(positives - pred),
        "recall_on_earlier_examples": f"{len(predicted & early_examples)}/{len(early_examples)}",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Score predicted relevant cases against Suva's labels.")
    ap.add_argument("predictions", type=Path, help="text file with case numbers")
    args = ap.parse_args(argv)
    predicted = set(CASE_RE.findall(args.predictions.read_text(encoding="utf-8")))
    json.dump(evaluate(predicted), sys.stdout, indent=2, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
