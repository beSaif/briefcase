"""Case sets and text access: the H2 gate, labelled train rulings, the 98 Q2 rulings, Suva's picks and summaries."""
import glob
import html
import json
import os
import re

import pandas as pd

import config as C

# Sentences in which the Federal Supreme Court states what is in dispute (DE / FR / IT)
ISSUE_RE = re.compile(
    r"(Streitig|Strittig|Umstritten|Unbestritten und streitig|Zu prüfen|Zu beurteilen|Streitgegenstand|Es stellt sich die Frage"
    r"|est litigieu|Le litige porte|Est seule litigieuse|Il s'agit de (?:déterminer|savoir|examiner)|La question (?:litigieuse|à trancher)|est de savoir si"
    r"|è controvers|[Oo]ggetto del contendere|Litigios[ao] è|Si tratta di (?:stabilire|esaminare)|Controvers[ao] è)",
    re.I)
ISSUE_CHARS = 1800


def json_file_for(case_number, decision_date):
    """data/<split>/decisions/<dd-mm-yyyy>-<chamber>_<nr>-<year>.json"""
    y, m, d = decision_date.split("-")
    return f"{d}-{m}-{y}-{case_number.replace('/', '-')}.json"


def load_decision(split, json_file):
    with open(os.path.join(C.DATA, split, "decisions", json_file), encoding="utf-8") as fh:
        return json.load(fh)


def gate(f):
    """H2 gate: social-insurance chambers 8C/9C, accident/military (UV/MV) or disability (IV), not procedural."""
    uv = f.subject_area.fillna("").str.contains(r"Unfall|accidents?|infortuni|Militär|militaire|militare", case=False)
    iv = f.subject_area.fillna("").str.contains(r"Invaliden|invalidité|invalidità", case=False)
    procedural = f.outcome.isin(["inadmissible", "written_off"]) | (f.judges.fillna(3) <= 1)
    g = f[f.chamber.isin(["8C", "9C"]) & (uv | iv) & ~procedural].copy()
    g["area"] = ["UV/MV" if u else "IV" for u in uv[g.index]]
    return g


def train_cases():
    """The 220 gated rulings of the labelled window (Oct 2025 – Mar 2026); y = in Suva's xlsx."""
    f = pd.read_csv(os.path.join(C.OUT, "features.csv"))
    g = gate(f[f.in_window])
    g["quarter"] = g.decision_date.str[:4] + " Q" + ((g.decision_date.str[5:7].astype(int) - 1) // 3 + 1).astype(str)
    g["json_file"] = [json_file_for(c, d) for c, d in zip(g.case_number, g.decision_date)]
    g["split"] = C.TRAIN_SPLIT
    g["y"] = g.in_xlsx.astype(bool)
    return g.reset_index(drop=True)


def test_cases():
    """The 98 H2-gated Q2/2026 rulings (decision date Apr–Jun 2026)."""
    f = pd.read_csv(os.path.join(C.RELEVANT, C.TEST_SPLIT, "funnel.csv"))
    t = f[f.H2].copy()
    t["split"], t["quarter"], t["y"] = C.TEST_SPLIT, "2026 Q2", None
    return t.reset_index(drop=True)


def cases(split):
    return train_cases() if split == "train" else test_cases()


def picks():
    """Every ruling Suva picked: xlsx (Q4/2025 + Q1/2026) and example summaries (from Q3/2025)."""
    lab = pd.read_csv(os.path.join(C.OUT, "labels.csv"))
    p = lab[lab.in_xlsx | lab.in_summaries].copy()
    p["json_file"] = [json_file_for(c, d) for c, d in zip(p.case_number, p.decision_date)]
    return p.reset_index(drop=True)


def summaries():
    """Suva's example summaries: {(case_number, 'de'|'fr'): text}."""
    out = {}
    for f in sorted(glob.glob(os.path.join(C.JUDG, "Export_*.html"))):
        m = re.match(r"Export_(\d{1,2}[A-Z])_(\d+)_(\d{4})", os.path.basename(f))
        if not m:
            continue
        cn = f"{m.group(1)}_{m.group(2)}/{m.group(3)}"
        txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", open(f, encoding="utf-8", errors="ignore").read())))
        for lang, mm in (("de", re.search(r"Text DE(.*?)Text FR", txt)),
                         ("fr", re.search(r"Text FR(.*?)(Link zum Urteil|Autor|$)", txt))):
            if mm and len(mm.group(1).strip()) > 50:
                out[(cn, lang)] = mm.group(1).strip()
    return out


def issue_text(d):
    """The court's own statement of the dispute (fallback: the start of the considerations after E. 1)."""
    cons = d.get("considerations") or ""
    m = ISSUE_RE.search(cons)
    if m:
        start = cons.rfind("\n", 0, m.start()) + 1
        return cons[start:start + ISSUE_CHARS].strip()
    m2 = re.search(r"\n\s*2\.?\s*\n", cons)
    start = m2.end() if m2 else min(len(cons), 1500)
    return cons[start:start + ISSUE_CHARS].strip()


def prompt_lang(decision_language):
    """French rulings get the French prompt; German and Italian rulings the German one."""
    return "fr" if decision_language == "fr" else "de"
