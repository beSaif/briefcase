"""Shared helpers for the nearest-neighbour hypothesis: case sets, multilingual text views, Suva summary anchors.

Text views per decision (all languages: DE / FR / IT):
  issue  the court's own statement of the dispute ("Streitig ist …", "Est litigieux …", "È controverso …")
         plus the paragraph that follows; fallback: the start of the considerations after admissibility (E. 1)
  chunks the full considerations split into overlapping windows, so long rulings are not truncated
"""
import glob
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))                       # analysis/ → common.py
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "llm_probe"))  # probe_common.gated_train

from common import DATA, JUDG, OUT, RELEVANT  # noqa: E402
from probe_common import gated_train, json_file_for  # noqa: E402

NN_OUT = os.path.join(OUT, "nn")
os.makedirs(NN_OUT, exist_ok=True)
TEST_SPLIT = "q2-2026-decided"

# Sentences in which the Federal Supreme Court states what is in dispute, per language.
ISSUE_RE = re.compile(
    r"(Streitig|Strittig|Umstritten|Unbestritten und streitig|Zu prüfen|Zu beurteilen|Streitgegenstand|Es stellt sich die Frage"
    r"|est litigieu|Le litige porte|Est seule litigieuse|Il s'agit de (?:déterminer|savoir|examiner)|La question (?:litigieuse|à trancher)|est de savoir si"
    r"|è controvers|[Oo]ggetto del contendere|Litigios[ao] è|Si tratta di (?:stabilire|esaminare)|Controvers[ao] è)",
    re.I)
ISSUE_CHARS = 1800
CHUNK_CHARS, CHUNK_OVERLAP = 3000, 500   # ~700–900 tokens per chunk, well inside bge-m3's 8,192


def load_decision(split, json_file):
    with open(os.path.join(DATA, split, "decisions", json_file), encoding="utf-8") as fh:
        return json.load(fh)


def issue_text(d):
    """The court's statement of the dispute; returns (text, found_marker)."""
    cons = d.get("considerations") or ""
    m = ISSUE_RE.search(cons)
    if m:
        start = cons.rfind("\n", 0, m.start()) + 1  # start of the paragraph containing the marker
        return cons[start:start + ISSUE_CHARS].strip(), True
    # fallback: skip E. 1 (admissibility / standard of review boilerplate), take the next part
    m2 = re.search(r"\n\s*2\.?\s*\n", cons)
    start = m2.end() if m2 else min(len(cons), 1500)
    return cons[start:start + ISSUE_CHARS].strip(), False


def chunks(d):
    cons = d.get("considerations") or ""
    if not cons:
        return [(d.get("facts") or "")[:CHUNK_CHARS]]
    step = CHUNK_CHARS - CHUNK_OVERLAP
    return [cons[i:i + CHUNK_CHARS] for i in range(0, max(len(cons) - CHUNK_OVERLAP, 1), step)]


def train_cases():
    """220 gated train cases (Oct 2025 – Mar 2026), labelled by Suva's xlsx."""
    g = gated_train()
    g["split"] = "train"
    g["json_file"] = [json_file_for(c, d) for c, d in zip(g.case_number, g.decision_date)]
    return g


def q3_summary_positives():
    """Suva picks decided Jul–Sep 2025 that only have an example summary (outside the xlsx window)."""
    import pandas as pd
    lab = pd.read_csv(os.path.join(OUT, "labels.csv"))
    q3 = lab[lab.in_summaries & ~lab.in_xlsx & lab.in_train].copy()
    q3["json_file"] = [json_file_for(c, d) for c, d in zip(q3.case_number, q3.decision_date)]
    q3["split"] = "train"
    return q3


def test_cases():
    """H2-gated test cases from the funnel (q2-2026-decided)."""
    import pandas as pd
    f = pd.read_csv(os.path.join(RELEVANT, TEST_SPLIT, "funnel.csv"))
    t = f[f.H2].copy()
    t["split"] = TEST_SPLIT
    return t


def summary_anchors():
    """Suva's example summaries: one German and one French text per case (Text DE / Text FR in the export)."""
    out = []
    for f in sorted(glob.glob(os.path.join(JUDG, "Export_*.html"))):
        m = re.match(r"Export_(\d{1,2}[A-Z])_(\d+)_(\d{4})", os.path.basename(f))
        if not m:
            continue
        cn = f"{m.group(1)}_{m.group(2)}/{m.group(3)}"
        raw = open(f, encoding="utf-8", errors="ignore").read()
        txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw)))
        de = re.search(r"Text DE(.*?)Text FR", txt)
        fr = re.search(r"Text FR(.*?)(Link zum Urteil|Autor|$)", txt)
        for lang, mm in (("de", de), ("fr", fr)):
            if mm and len(mm.group(1).strip()) > 50:
                out.append({"case_number": cn, "lang": lang, "text": mm.group(1).strip()})
    return out
