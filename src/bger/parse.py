"""Parsers for the two bger.ch page types we crawl.

1. The daily "Neue Entscheide" list (index_aza.php?mode=news&date=YYYYMMDD):
   every decision newly published on that day, with decision date, case number,
   subject area and a short title.
2. A single decision (index.php?type=show_document&highlight_docid=aza://...):
   the full text, split into header / facts / considerations / operative part.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup

BASE = "https://search.bger.ch/ext/eurospider/live/de/php/aza/http"


def decode(raw: bytes) -> str:
    """bger.ch declares utf-8 but frequently serves windows-1252; try both."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def news_url(day: date, lang: str = "de") -> str:
    return f"{BASE}/index_aza.php?date={day:%Y%m%d}&lang={lang}&mode=news"


def document_url(docid: str, lang: str = "de") -> str:
    return f"{BASE}/index.php?highlight_docid={docid}&lang={lang}&zoom=&type=show_document"


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


@dataclass
class IndexEntry:
    case_number: str  # e.g. "8C_129/2025"
    docid: str  # e.g. "aza://11-11-2025-8C_129-2025"
    published_date: str  # ISO date the decision appeared on bger.ch
    decision_date: str  # ISO date of the decision itself
    chamber: str  # case number prefix, e.g. "8C"
    subject_area: str  # "Sachgebiet", e.g. "Unfallversicherung"
    title: str  # short description shown below the subject area
    starred: bool  # marked for publication in the official BGE collection
    url: str

    def to_dict(self) -> dict:
        return asdict(self)


def parse_news_page(html: str, published: date) -> list[IndexEntry]:
    soup = BeautifulSoup(html, "lxml")
    entries: list[IndexEntry] = []
    current: IndexEntry | None = None

    for tr in soup.find_all("tr"):
        tds = tr.find_all("td", recursive=False)
        if len(tds) != 5:
            continue
        link = tds[2].find("a", href=re.compile("show_document"))
        if link is not None:
            docid = parse_qs(urlparse(link["href"]).query).get("highlight_docid", [""])[0]
            case_number = _clean(link.get_text())
            # the BGE star is appended to the subject area ("Unfallversicherung*");
            # also accept it in the otherwise empty first/fourth columns
            subject = _clean(tds[4].get_text())
            star_cell = _clean(tds[3].get_text()) + _clean(tds[0].get_text()) + subject[-1:]
            try:
                decided = datetime.strptime(_clean(tds[1].get_text()), "%d.%m.%Y").date().isoformat()
            except ValueError:
                decided = ""
            current = IndexEntry(
                case_number=case_number,
                docid=docid,
                published_date=published.isoformat(),
                decision_date=decided,
                chamber=case_number.split("_")[0],
                subject_area=subject.rstrip("*").strip(),
                title="",
                starred="*" in star_cell or bool(tds[3].find("img")),
                url=document_url(docid),
            )
            entries.append(current)
        elif current is not None and not current.title:
            text = _clean(tds[4].get_text())
            if text:
                current.title = text.rstrip(",").strip()

    return entries


# --- full decisions -------------------------------------------------------

_HEADING_FACTS = re.compile(r"^(Sachverhalt|Faits|Fatti|Fatto)\s*:?$", re.I)
_HEADING_CONSIDERATIONS = re.compile(
    r"^(Erwägungen?|Considérant en droit|Considérant en fait et en droit|Considérants?|Diritto|"
    r"Considerando in diritto|Considerando in fatto e in diritto|in Erwägung[, ].*|"
    r"Ritenuto in fatto e consider(ando|ato) in diritto|.{0,40}zieht in Erwägung|erwägt)\s*:?$",
    re.I,
)
# "Demnach erkennt das Bundesgericht:", "Demnach erkennt die Einzelrichterin:", "verfügt der Präsident:",
# "Par ces motifs, le Tribunal fédéral prononce :", "Per questi motivi, il Tribunale federale pronuncia:"
_HEADING_DISPOSITIVE = re.compile(
    r"^(Demnach\s+(erkennt|verfügt|beschliesst)\b|Par ces motifs\b|Per questi motivi\b|"
    r"(erkennt|verfügt|beschliesst)\s+(das|der|die)\b)",
    re.I,
)
_SUBJECT_LABEL = re.compile(r"^(Gegenstand|Objet|Oggetto)\s*:?$", re.I)
_DATE_LINE = re.compile(r"^(Urteil|Arrêt|Sentenza|Entscheid|Beschluss|Ordonnance|Verfügung|Decreto)\b", re.I)

_LANG_BY_KEYWORD = {
    "de": re.compile(r"^(Urteil|Verfügung|Beschluss|Entscheid)\b"),
    "fr": re.compile(r"^(Arrêt|Ordonnance|Décision)\b"),
    "it": re.compile(r"^(Sentenza|Decreto|Ordinanza|Decisione)\b"),
}
_STOPWORDS = {
    "de": {"der", "die", "das", "und", "nicht", "ist", "des", "dem", "zu", "mit"},
    "fr": {"le", "la", "les", "et", "est", "des", "du", "que", "pas", "une"},
    "it": {"il", "di", "che", "è", "della", "del", "non", "una", "per", "dei"},
}


def _guess_language(text: str) -> str:
    words = re.findall(r"[a-zàâäçéèêëîïôöùûüè]+", text.lower()[:20_000])
    scores = {lang: sum(w in sw for w in words) for lang, sw in _STOPWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else ""


@dataclass
class Decision:
    case_number: str
    docid: str
    url: str
    language: str
    date_line: str  # e.g. "Urteil vom 11. November 2025"
    division: str  # e.g. "IV. öffentlich-rechtliche Abteilung"
    subject: str  # "Gegenstand" / "Objet" block
    header: str
    facts: str
    considerations: str
    dispositive: str
    full_text: str
    meta: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _paragraphs(soup: BeautifulSoup) -> list[str]:
    # bger.ch wraps the text in #highlight_content; entscheidsuche.ch copies only div.content
    content = soup.select_one("#highlight_content .content") or soup.select_one("div.content")
    if content is None:
        return []
    paras = [_clean(p.get_text(" ")) for p in content.select("div.para")]
    # collapse runs of empty paragraphs into a single blank
    out: list[str] = []
    for p in paras:
        if not p and (not out or not out[-1]):
            continue
        out.append(p)
    while out and not out[0]:
        out.pop(0)
    return out


def parse_decision(html: str, docid: str, case_number: str = "") -> Decision:
    soup = BeautifulSoup(html, "lxml")
    paras = _paragraphs(soup)
    nonempty = [p for p in paras if p]

    def find(rx: re.Pattern, start: int = 0) -> int:
        for i in range(start, len(paras)):
            if rx.match(paras[i]):
                return i
        return -1

    i_facts = find(_HEADING_FACTS)
    i_cons = find(_HEADING_CONSIDERATIONS, max(i_facts, 0))
    i_disp = find(_HEADING_DISPOSITIVE, max(i_cons, 0))

    def join(a: int, b: int) -> str:
        return "\n".join(paras[a:b]).strip()

    end_header = next(i for i in (i_facts, i_cons, i_disp, len(paras)) if i >= 0)
    header = join(0, end_header)
    facts = join(i_facts + 1, i_cons if i_cons >= 0 else (i_disp if i_disp >= 0 else len(paras))) if i_facts >= 0 else ""
    considerations = join(i_cons + 1, i_disp if i_disp >= 0 else len(paras)) if i_cons >= 0 else ""
    dispositive = join(i_disp, len(paras)) if i_disp >= 0 else ""

    header_lines = [p for p in paras[:end_header] if p]
    date_line = next((p for p in header_lines if _DATE_LINE.match(p)), "")
    division = next((p for p in header_lines if re.search(r"Abteilung|Cour|Corte", p)), "")

    subject = ""
    for i, p in enumerate(paras[:end_header]):
        if _SUBJECT_LABEL.match(p):
            block = []
            for q in paras[i + 1 : end_header]:
                if not q:
                    if block:
                        break
                    continue
                block.append(q)
            subject = " ".join(block).rstrip(",").strip()
            break

    language = ""
    for lang, rx in _LANG_BY_KEYWORD.items():
        if date_line and rx.search(date_line):
            language = lang
            break
    if not language:  # no recognisable date line: count common words in the body
        language = _guess_language("\n".join(paras[end_header:]) or "\n".join(paras))

    if not case_number:
        case_number = next((p for p in header_lines if re.fullmatch(r"\d+[A-Z]_\d+/\d{4}", p)), "")

    return Decision(
        case_number=case_number,
        docid=docid,
        url=document_url(docid),
        language=language,
        date_line=date_line,
        division=division,
        subject=subject,
        header=header,
        facts=facts,
        considerations=considerations,
        dispositive=dispositive,
        full_text="\n".join(paras).strip(),
        meta={"paragraphs": len(nonempty), "chars": sum(len(p) for p in nonempty)},
    )
