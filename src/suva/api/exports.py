"""Exports in Suva's own formats.

* ranked list  -> CSV / XLSX whose first columns follow judgements/BG_Urteile_*.xlsx
                  ('Jahr / Quartal', 'Urteilsnummer / Titel', 'Erstellt', ...)
* one summary  -> HTML in the exact layout of judgements/Export_*.html (SharePoint import)
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import io
import re

MONTHS = {
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
           "November", "Dezember"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
           "novembre", "décembre"],
    "it": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
           "ottobre", "novembre", "dicembre"],
}


def quarter(date: str | None) -> str:
    if not date or len(date) < 7:
        return ""
    return f"{date[:4]} Q{(int(date[5:7]) - 1) // 3 + 1}"


def swiss_date(date: str | None) -> str:
    if not date or len(date) < 10:
        return ""
    return f"{date[8:10]}.{date[5:7]}.{date[:4]}"


def long_date(date: str | None, lang: str) -> str:
    if not date or len(date) < 10:
        return ""
    y, m, d = int(date[:4]), int(date[5:7]), int(date[8:10])
    mon = MONTHS.get(lang, MONTHS["de"])[m - 1]
    if lang == "de":
        return f"{d}. {mon} {y}"
    if lang == "fr":
        return f"{'1er' if d == 1 else d} {mon} {y}"
    return f"{d} {mon} {y}"


def default_title(case: str, date: str | None, lang: str) -> str:
    """Suva's heading convention, in the language of the judgement."""
    if lang == "fr":
        return f"Arrêt du TF {case} du {long_date(date, 'fr')}".strip()
    if lang == "it":
        return f"Sentenza del TF {case} del {long_date(date, 'it')}".strip()
    return f"BGer-Urteil {case} vom {long_date(date, 'de')}".strip()


# ---------------------------------------------------------------- ranked list
LIST_COLUMNS = [
    # (key, header, xlsx width)  -- the first three are Suva's own list columns
    ("quarter", "Jahr / Quartal", 14),
    ("case_number", "Urteilsnummer / Titel", 22),
    ("created", "Erstellt", 19),
    ("rank", "Rang", 7),
    ("score", "Relevanz (0-100)", 10),
    ("band", "Stufe", 9),
    ("verdict", "Entscheid Jurist/in", 14),
    ("reason", "Begründung", 70),
    ("title", "Titel / Gegenstand", 40),
    ("decision_date", "Urteilsdatum", 12),
    ("published_date", "Publiziert", 12),
    ("chamber", "Abteilung", 9),
    ("subject_area", "Rechtsgebiet", 28),
    ("language", "Sprache", 8),
    ("summary_de", "Zusammenfassung DE", 14),
    ("summary_fr", "Zusammenfassung FR", 14),
    ("url", "Link zum Urteil", 30),
]
STATUS_DE = {"generated": "Entwurf", "edited": "bearbeitet", "approved": "freigegeben"}
BAND_DE = {"high": "hoch", "medium": "mittel", "low": "tief"}


def local_time(iso: str | None) -> str:
    """UTC timestamp from the store -> Swiss local time 'YYYY-MM-DD HH:MM:SS' (as in Suva's 'Erstellt')."""
    if not iso:
        return ""
    try:
        from zoneinfo import ZoneInfo
        t = dt.datetime.fromisoformat(iso)
        if t.tzinfo:
            t = t.astimezone(ZoneInfo("Europe/Zurich"))
        return t.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:  # noqa: BLE001 - no tz database: keep the stored time
        return iso[:19].replace("T", " ")


def list_rows(items: list[dict], lang: str = "de") -> list[dict]:
    out = []
    for i, r in enumerate(items, 1):
        reason = (r.get(f"explanation_{lang}") or r.get("explanation_de") or r.get("explanation_fr") or "")
        out.append({
            "quarter": quarter(r.get("decision_date")),
            "case_number": r.get("case_number") or "",
            "created": local_time(r.get("summary_created")),
            "rank": i if r.get("score") is not None else "",
            "score": round(r["score"]) if r.get("score") is not None else "",
            "band": BAND_DE.get(r.get("band") or "", r.get("band") or ""),
            "verdict": {1: "relevant", 0: "nicht relevant"}.get(r.get("override"), ""),
            "reason": re.sub(r"\s+", " ", reason).strip(),
            "title": r.get("title") or "",
            "decision_date": swiss_date(r.get("decision_date")),
            "published_date": swiss_date(r.get("published_date")),
            "chamber": r.get("chamber") or "",
            "subject_area": r.get("subject_area") or "",
            "language": (r.get("language") or "").upper(),
            "summary_de": STATUS_DE.get(r.get("summary_de") or "", ""),
            "summary_fr": STATUS_DE.get(r.get("summary_fr") or "", ""),
            "url": r.get("url") or "",
        })
    return out


def to_csv(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")  # Swiss Excel opens ';' files directly
    w.writerow([h for _, h, _ in LIST_COLUMNS])
    for r in rows:
        w.writerow([r[k] for k, _, _ in LIST_COLUMNS])
    return ("﻿" + buf.getvalue()).encode("utf-8")  # BOM: Excel detects UTF-8 (umlauts)


def to_xlsx(rows: list[dict], sheet: str = "Urteile") -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = sheet[:31]
    ws.append([h for _, h, _ in LIST_COLUMNS])
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="E8EDF3")
        cell.alignment = Alignment(vertical="top", wrap_text=True)
    url_col = [k for k, _, _ in LIST_COLUMNS].index("url") + 1
    for r in rows:
        vals = []
        for k, _, _ in LIST_COLUMNS:
            v = r[k]
            if k == "created" and v:
                try:
                    v = dt.datetime.fromisoformat(v)
                except ValueError:
                    pass
            vals.append(v)
        ws.append(vals)
        cell = ws.cell(row=ws.max_row, column=url_col)
        if r["url"]:
            cell.hyperlink = r["url"]
            cell.value = "Urteil öffnen"
            cell.font = Font(color="0563C1", underline="single")
        ws.cell(row=ws.max_row, column=3).number_format = "dd.mm.yyyy hh:mm"
    for i, (_, _, width) in enumerate(LIST_COLUMNS, 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = ws.dimensions
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------- one summary
def _paras(text: str) -> str:
    parts = [p.strip() for p in re.split(r"\n\s*\n|\r\n\s*\r\n", text or "") if p.strip()]
    if len(parts) == 1 and "\n" in parts[0]:
        parts = [p.strip() for p in parts[0].split("\n") if p.strip()]
    return "".join(f"<p>{html.escape(p, quote=False)}</p>" for p in parts)


def summary_html(d: dict, sums: dict[str, dict], author: str = "") -> str:
    """Same skeleton as Suva's Export_*.html: h1 title, Text DE, Text FR, Link zum Urteil, Autor."""
    lang = d.get("language") or "de"
    case = d.get("case_number") or d["id"]
    pick = sums.get(lang) if lang in sums else sums.get("de") or sums.get("fr") or {}
    title = (pick or {}).get("title") or default_title(case, d.get("decision_date"), lang)
    link_text = f"{case} {swiss_date(d.get('decision_date'))} - Schweizerisches Bundesgericht".replace("  ", " ")
    url = d.get("url") or ""
    link = (f'<a href="{html.escape(url)}">{html.escape(link_text, quote=False)}</a>' if url
            else html.escape(link_text, quote=False))
    t = html.escape(title, quote=False)
    return (
        '<!DOCTYPE html><html lang="de"><head><meta charset="UTF-8">'
        f"<title>{t}</title></head><body><hr><h1>{t}</h1>"
        f"<h2>Text DE</h2>{_paras((sums.get('de') or {}).get('text', ''))}"
        f"<h2>Text FR</h2>{_paras((sums.get('fr') or {}).get('text', ''))}"
        f"<h2>Link zum Urteil</h2><p>{link}</p>"
        f"<h2>Autor</h2><p>{html.escape(author or '', quote=False)}</p><hr></body></html>"
    )


def export_filename(case: str, ext: str) -> str:
    return "Export_" + re.sub(r"[^0-9A-Za-z]+", "_", case).strip("_") + "." + ext
