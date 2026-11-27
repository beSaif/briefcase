"""Apply the Phase A selection funnel (H1 → H1+subject → H2) to a decisions folder and collect the survivors.

Stages (see analysis/output/theory.md):
  H1          chamber is 8C or 9C (social-insurance chambers)
  H1_subject  H1 and subject area is UV/MV (accident/military) or IV (disability)
  H2          H1_subject and not procedural (inadmissible, written off, single judge)

Outputs in analysis/relevant/<split>/:
  funnel.csv   one row per decision passing H1: case_number, json_file, chamber, subject_area, area,
               outcome, judges, H1, H1_subject, H2
  decisions/   copies of the decision JSON files that pass H1_subject (H2 is a subset; filter via funnel.csv)
Run: uv run --no-project --with pandas python analysis/funnel.py [split]   (default split: q2-2026-decided)
"""
import glob
import json
import os
import re
import shutil
import sys

import pandas as pd

from common import DATA, RELEVANT
from features import judge_count, outcome  # same parsers as the training analysis

UV_AREA = re.compile(r"Unfall|accidents?|infortuni|Militär|militaire|militare", re.I)
IV_AREA = re.compile(r"Invaliden|invalidité|invalidità", re.I)


def main(split="q2-2026-decided"):
    src = os.path.join(DATA, split, "decisions")
    files = sorted(glob.glob(os.path.join(src, "*.json")))
    if not files:
        sys.exit(f"no decisions found in {src}")
    rows = []
    for f in files:
        with open(f, encoding="utf-8") as fh:
            d = json.load(fh)
        ix = d["index"]
        if ix.get("chamber") not in ("8C", "9C"):
            continue
        sa = ix.get("subject_area") or ""
        area = "UV/MV" if UV_AREA.search(sa) else "IV" if IV_AREA.search(sa) else "other"
        out = outcome(d.get("dispositive") or "")
        judges = judge_count(d.get("header") or "")
        procedural = out in ("inadmissible", "written_off") or (judges is not None and judges <= 1)
        h1_subject = area != "other"
        rows.append(dict(case_number=d["case_number"], json_file=os.path.basename(f), chamber=ix.get("chamber"),
                         subject_area=sa, area=area, outcome=out, judges=judges,
                         H1=True, H1_subject=h1_subject, H2=h1_subject and not procedural))
    df = pd.DataFrame(rows).sort_values(["H2", "H1_subject", "area", "case_number"], ascending=[False, False, True, True])

    dest = os.path.join(RELEVANT, split)
    ddir = os.path.join(dest, "decisions")
    if os.path.isdir(ddir):
        shutil.rmtree(ddir)  # rebuild from scratch so stale copies never linger
    os.makedirs(ddir)
    df.to_csv(os.path.join(dest, "funnel.csv"), index=False)
    for name in df[df.H1_subject].json_file:
        shutil.copy2(os.path.join(src, name), ddir)

    print(f"{split}: {len(files)} decisions")
    print(f"  H1 (8C/9C):                {len(df)}")
    print(f"  H1 + subject (UV/MV, IV):  {df.H1_subject.sum()}  (UV/MV {(df.area == 'UV/MV').sum()}, IV {(df.area == 'IV').sum()})")
    print(f"  H2 (not procedural):       {df.H2.sum()}  (UV/MV {(df.H2 & (df.area == 'UV/MV')).sum()}, IV {(df.H2 & (df.area == 'IV')).sum()})")
    print(f"→ {dest}/funnel.csv, {df.H1_subject.sum()} JSON files in {ddir}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
