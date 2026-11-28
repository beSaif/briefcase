"""Suva's human-written example summaries (judgements/Export_*.html) and the Excel label list.

Each export has the fixed layout  <h1>title</h1> <h2>Text DE</h2> <p>..</p>
<h2>Text FR</h2> <p>..</p> <h2>Link zum Urteil</h2> .. <h2>Autor</h2> ..
"""
from __future__ import annotations

import datetime as dt
import html
import re
import zipfile
from pathlib import Path

from . import config

CASE_RE = re.compile(r"\b(\d{1,2}[A-Z])[_ ](\d{1,4})/(\d{4})\b")


def norm_case(s: str) -> str | None:
    """'8C_178/2025' from any string containing a case number; None if absent."""
    m = CASE_RE.search(s.replace("-", "_") if "/" not in s else s)
    return f"{m.group(1)}_{m.group(2)}/{m.group(3)}" if m else None


def _blocks(fragment: str) -> str:
    t = re.sub(r"<br\s*/?>", "\n", fragment)
    t = re.sub(r"</(p|div|li|h\d)>", "\n\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    paras = [re.sub(r"[ \t]+", " ", p).strip() for p in re.split(r"\n\s*\n", t)]
    return "\n\n".join(p for p in paras if p)


def parse_example(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8", errors="replace")
    title = _blocks(re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S).group(1)) if "<h1" in raw else path.stem
    parts = re.split(r"<h2[^>]*>(.*?)</h2>", raw, flags=re.S)
    sec = {_blocks(parts[i]).strip(): parts[i + 1] for i in range(1, len(parts) - 1, 2)}
    m = re.match(r"Export_(\d{1,2}[A-Z])_(\d+)_(\d{4})", path.name)
    case = f"{m.group(1)}_{m.group(2)}/{m.group(3)}" if m else norm_case(title)
    link = re.search(r'href="([^"]+)"', sec.get("Link zum Urteil", ""))
    return {
        "case_number": case,
        "title": title,
        "text_de": _blocks(sec.get("Text DE", "")),
        "text_fr": _blocks(sec.get("Text FR", "")),
        "author": _blocks(sec.get("Autor", "")),
        "link": html.unescape(link.group(1)) if link else _blocks(sec.get("Link zum Urteil", "")),
        "source_file": path.name,
    }


def load_examples() -> list[dict]:
    return [parse_example(p) for p in sorted(config.JUDGEMENTS_DIR.glob("Export_*.html"))]


def load_labels(xlsx: Path | None = None) -> list[dict]:
    """Rows of BG_Urteile_2025_Q4_2026_Q1.xlsx: Suva's complete relevant list for two quarters.

    Returns dicts {quarter, raw, case_number (None for non-BGer entries), created (ISO)}.
    Parsed with the stdlib only, so it works without openpyxl.
    """
    xlsx = xlsx or next(config.JUDGEMENTS_DIR.glob("*.xlsx"))
    z = zipfile.ZipFile(xlsx)
    shared = [html.unescape(re.sub(r"<[^>]+>", "", x))
              for x in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode("utf-8"), flags=re.S)]
    sheet = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    out = []
    for row in re.findall(r"<row[^>]*>(.*?)</row>", sheet, flags=re.S)[1:]:
        cells = {}
        for ref, attrs, val in re.findall(r'<c r="([A-Z]+)\d+"([^>]*)>.*?<v>(.*?)</v>', row, flags=re.S):
            cells[ref] = shared[int(val)] if 't="s"' in attrs else val
        if "B" not in cells:
            continue
        created = None
        if cells.get("C"):
            created = (dt.datetime(1899, 12, 30) + dt.timedelta(days=float(cells["C"]))).isoformat(timespec="seconds")
        out.append({"quarter": cells.get("A"), "raw": cells["B"], "case_number": norm_case(cells["B"]), "created": created})
    return out
