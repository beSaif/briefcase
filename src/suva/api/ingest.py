"""Add a judgement that is not in the crawled pools: from pasted text.

The pasted text is split into header / facts / considerations / operative part
with the same parser the crawler uses (bger.parse), so it renders and scores
like any crawled decision.
"""
from __future__ import annotations

import hashlib
import html
import re

from .. import examples, store
from .exports import MONTHS

MANUAL_POOL = "manual"


def _parse_date(line: str) -> str | None:
    """'Urteil vom 11. November 2025' / 'Arrêt du 9 juillet 2025' / '1er avril 2026' -> ISO date."""
    m = re.search(r"(\d{1,2})(?:er)?\.?\s+([A-Za-zÀ-ÿä]+)\s+(\d{4})", line)
    if m:
        name = m.group(2).lower()
        for months in MONTHS.values():
            if name in [x.lower() for x in months]:
                mon = [x.lower() for x in months].index(name) + 1
                return f"{int(m.group(3)):04d}-{mon:02d}-{int(m.group(1)):02d}"
    m = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b", line)
    if m:
        return f"{int(m.group(3)):04d}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return None


def parse_text(text: str) -> dict:
    from bger import parse as bp

    lines = [ln.strip() for ln in text.replace("\r\n", "\n").split("\n")]
    body = "".join(f'<div class="para">{html.escape(ln)}</div>' for ln in lines)
    dec = bp.parse_decision(f'<html><body><div class="content">{body}</div></body></html>', docid="")
    return {
        "case_number": examples.norm_case(dec.case_number or text[:3000]),
        "language": dec.language or None,
        "decision_date": _parse_date(dec.date_line) if dec.date_line else None,
        "division": dec.division or None,
        "title": dec.subject or None,
        "header": dec.header, "facts": dec.facts, "considerations": dec.considerations,
        "dispositive": dec.dispositive, "full_text": dec.full_text,
    }


def add_pasted(c, text: str, *, case_number: str | None = None, decision_date: str | None = None,
               language: str | None = None, title: str | None = None) -> str:
    p = parse_text(text)
    case = examples.norm_case(case_number or "") or p["case_number"]
    date = decision_date or p["decision_date"]
    if case:
        did = "manual-" + re.sub(r"[^0-9A-Za-z]+", "-", case).strip("-")
    else:
        did = "manual-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]
    chamber = re.match(r"\d+[A-Z]", case).group(0) if case else None
    url = None
    if case:  # bger.ch search for the number; works whether or not it is published yet
        url = ("https://search.bger.ch/ext/eurospider/live/de/php/aza/http/index.php?lang=de&type=simple_query"
               f"&query_words={case.replace('/', '%2F')}&top_subcollection_aza=all")
    rec = {
        "id": did, "case_number": case or "—", "decision_date": date, "published_date": None,
        "chamber": chamber, "subject_area": None, "title": title or p["title"], "starred": 0,
        "language": language or p["language"] or "de", "url": url, "division": p["division"],
        "header": p["header"], "facts": p["facts"], "considerations": p["considerations"],
        "dispositive": p["dispositive"], "full_text": p["full_text"], "chars": len(p["full_text"]),
        "source": "manual",
    }
    store.upsert_decision(c, rec, MANUAL_POOL)
    c.commit()
    return did


def add_to_manual_pool(c, decision_id: str) -> None:
    c.execute("INSERT OR IGNORE INTO decision_pools VALUES(?,?)", (decision_id, MANUAL_POOL))
    c.commit()
