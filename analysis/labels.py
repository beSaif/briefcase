"""Build the canonical positive-label table from Suva's xlsx + example-summary HTML exports.

Output: analysis/output/labels.csv with one row per case number:
  case_number, in_xlsx, in_summaries, quarter_xlsx, erstellt, decision_date, published_date,
  quarter_by_decision, quarter_by_publication, in_train, note
Run: uv run --no-project --with pandas --with openpyxl python analysis/labels.py
"""
import glob
import json
import os
import re

import pandas as pd

from common import CASE_RE, DATA, JUDG, OUT

# Rows in the xlsx that are not in canonical "8C_123/2025" form, mapped by hand after reading them.
MANUAL = {
    "BGer-Urteil 458/2025 vom 18. November 2025": ("8C_458/2025", "chamber missing in xlsx; 8C_458/2025 (Export_8C_458_2025.html) decided 2025-11-18"),
    "Entscheid des Kantonsgerichts Basel-Landschaft vom 5. Februar 2026": (None, "cantonal decision, not a Federal Supreme Court ruling: out of scope"),
}


def quarter(date):
    if not isinstance(date, str) or len(date) < 7:
        return None
    y, m = int(date[:4]), int(date[5:7])
    return f"{y} Q{(m - 1) // 3 + 1}"


def main():
    x = pd.read_excel(os.path.join(JUDG, "BG_Urteile_2025_Q4_2026_Q1.xlsx"))
    rows, skipped = {}, []
    for _, r in x.iterrows():
        raw = str(r["Urteilsnummer / Titel"]).strip()
        note = ""
        m = CASE_RE.search(raw)
        if m:
            cn = m.group(0)
        elif raw in MANUAL:
            cn, note = MANUAL[raw]
        else:
            cn, note = None, "unparsed"
        if cn is None:
            skipped.append((raw, note))
            continue
        rows[cn] = dict(case_number=cn, in_xlsx=True, in_summaries=False, quarter_xlsx=r["Jahr / Quartal"],
                        erstellt=str(r["Erstellt"])[:10], note=note)

    for f in sorted(glob.glob(os.path.join(JUDG, "Export_*.html"))):
        m = re.match(r"Export_(\d{1,2}[A-Z])_(\d+)_(\d{4})", os.path.basename(f))
        if not m:
            continue
        cn = f"{m.group(1)}_{m.group(2)}/{m.group(3)}"
        rows.setdefault(cn, dict(case_number=cn, in_xlsx=False, quarter_xlsx=None, erstellt=None, note=""))
        rows[cn]["in_summaries"] = True

    idx = {}
    for split in ("train", "q2-2026", "q2-2026-decided"):
        with open(os.path.join(DATA, split, "index.jsonl"), encoding="utf-8") as fh:
            for line in fh:
                j = json.loads(line)
                idx.setdefault(j["case_number"], dict(j, split=split))

    for cn, r in rows.items():
        j = idx.get(cn, {})
        r["decision_date"] = j.get("decision_date")
        r["published_date"] = j.get("published_date")
        r["split"] = j.get("split")
        r["in_train"] = j.get("split") == "train"
        r["quarter_by_decision"] = quarter(r["decision_date"])
        r["quarter_by_publication"] = quarter(r["published_date"])

    df = pd.DataFrame(rows.values()).sort_values(["in_xlsx", "decision_date"], ascending=[False, True])
    df.to_csv(os.path.join(OUT, "labels.csv"), index=False)

    xl = df[df.in_xlsx]
    print(f"xlsx rows: {len(x)}  → in-scope positives: {len(xl)}  skipped: {skipped}")
    print(f"in train pool: {xl.in_train.sum()}/{len(xl)}  missing: {xl[~xl.in_train].case_number.tolist()}")
    print(f"xlsx quarter == decision-date quarter:    {(xl.quarter_xlsx == xl.quarter_by_decision).sum()}/{len(xl)}")
    print(f"xlsx quarter == publication-date quarter: {(xl.quarter_xlsx == xl.quarter_by_publication).sum()}/{len(xl)}")
    print(f"summaries: {df.in_summaries.sum()}  both: {(df.in_summaries & df.in_xlsx).sum()}")
    so = df[df.in_summaries & ~df.in_xlsx]
    print(f"summary-only cases ({len(so)}):")
    print(so[["case_number", "decision_date", "published_date", "split"]].to_string(index=False))


if __name__ == "__main__":
    main()
