"""Deterministic reading of a judgement: parties, lower court, outcome, consideration numbers,
cited articles, amounts and dates.  These "Eckdaten" are given to the writers and are the ground
truth the verifier checks the generated summaries against (no LLM involved here)."""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field

MONTHS = {
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
           "November", "Dezember"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
           "novembre", "décembre"],
    "it": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
           "ottobre", "novembre", "dicembre"],
}
_MONTH_IX = {m.lower(): i + 1 for ms in MONTHS.values() for i, m in enumerate(ms)}
_MONTH_IX.update({"maerz": 3, "fevrier": 2, "aout": 8, "decembre": 12})

SUVA_RE = re.compile(r"\bSuva\b|\bSUVA\b|Schweizerische Unfallversicherungsanstalt|Caisse nationale suisse d'assurance"
                     r"|\bCNA\b|\bINSAI\b|Istituto nazionale svizzero di assicurazione")
IV_RE = re.compile(r"IV-Stelle|Office de l'assurance-invalidité|office AI|Ufficio AI|Ufficio dell'assicurazione", re.I)
INSURER_RE = re.compile(r"\b(AXA|Allianz|Zurich|Zürich Versicherung|SWICA|Helsana|Baloise|Bâloise|Generali|Mobiliar|"
                        r"Vaudoise|Visana|Sympany|Groupe Mutuel|CSS|Concordia|Sanitas|Helvetia|Elips|Smile|Assura|"
                        r"Ersatzkasse|caisse supplétive|Versicherung|Assurance[s]? SA|assurances? SA|Assicurazion)", re.I)


def fmt_date(iso: str | None, lang: str) -> str:
    """'2025-09-01' -> '1. September 2025' (de) / '1er septembre 2025' (fr)."""
    if not iso:
        return ""
    d = dt.date.fromisoformat(iso[:10])
    month = MONTHS["fr" if lang == "fr" else ("it" if lang == "it" else "de")][d.month - 1]
    if lang == "fr":
        return f"{'1er' if d.day == 1 else d.day} {month} {d.year}"
    if lang == "it":
        return f"{'1°' if d.day == 1 else d.day} {month} {d.year}"
    return f"{d.day}. {month} {d.year}"


def make_title(case_number: str, decision_date: str | None, lang: str) -> str:
    """Title convention of all 55 examples: 'BGer-Urteil 8C_180/2025 vom 25. August 2025' /
    'Arrêt du TF 8C_129/2025 du 11 novembre 2025'."""
    if not decision_date:
        return f"Arrêt du TF {case_number}" if lang == "fr" else f"BGer-Urteil {case_number}"
    if lang == "fr":
        return f"Arrêt du TF {case_number} du {fmt_date(decision_date, 'fr')}".strip()
    return f"BGer-Urteil {case_number} vom {fmt_date(decision_date, 'de')}".strip()


def header_date(text: str) -> str | None:
    """'Urteil vom 29. Juni 2026' / 'Arrêt du 29 juin 2026' / 'Sentenza del 29 giugno 2026' in a pasted judgement."""
    m = re.search(r"(?:Urteil|Arrêt|Sentenza|Verfügung|Ordonnance|Decreto)\s+(?:vom|du|del)\s+(\d{1,2}(?:\.|er|°)?\s+\w+\s+\d{4})",
                  (text or "")[:3000])
    d = sorted(dates(m.group(1))) if m else []
    return d[0] if d else None


# ------------------------------------------------------------------ parties / lower court
def _party_block(header: str) -> tuple[str, str]:
    h = header or ""
    m = re.search(r"(Verfahrensbeteiligte|Participants à la procédure|Partecipanti al procedimento|Parti)\s*\n(.*?)"
                  r"\n\s*(Gegenstand|Objet|Oggetto)\b", h, re.S)
    if not m:
        return "", ""
    block = m.group(2)
    parts = re.split(r"\n\s*(?:gegen|contre|contro)\s*\n", block, maxsplit=1)
    return parts[0].strip(), (parts[1].strip() if len(parts) > 1 else "")


def _who(block: str) -> str:
    if not block:
        return "unknown"
    if SUVA_RE.search(block):
        return "suva"
    if IV_RE.search(block):
        return "iv"
    first = block.split("\n")[0]
    if re.match(r"^[A-Z]\._{3,}|^[A-Z]{1,2}\._*,?$", first.strip()) or "_____" in first:
        # anonymised natural person (possibly an anonymised company - check for AG/SA/Sàrl)
        if re.search(r"\b(AG|SA|Sàrl|GmbH|S\.A\.|Sagl)\b", block.split("vertreten")[0].split("représent")[0]):
            return "company"
        return "insured"
    if INSURER_RE.search(first):
        return "insurer"
    return "other"


def _lower_court(header: str) -> str:
    h = re.sub(r"\s+", " ", header or "")
    m = re.search(r"((?:Beschwerde|recours|ricorso) (?:gegen|contre|contro) .*?)(?: (?:vom|du|del) \d|\(|$)", h)
    return m.group(1).strip()[:200] if m else ""


# ------------------------------------------------------------------ outcome
OUTCOME_LABEL = {
    "rejected": ("abgewiesen", "rejeté"),
    "admitted": ("gutgeheissen", "admis"),
    "partially_admitted": ("teilweise gutgeheissen", "partiellement admis"),
    "inadmissible": ("Nichteintreten", "irrecevable"),
    "moot": ("abgeschrieben", "rayé du rôle"),
}


def classify_outcome(text: str) -> str | None:
    """Outcome of a dispositive item or a summary sentence about the appeal to the Federal Court."""
    t = re.sub(r"\s+", " ", text or "")
    if re.search(r"teilweise gutgeheissen|partiellement admis|parzialmente accolto|admis partiellement", t, re.I):
        return "partially_admitted"
    if re.search(r"nicht eingetreten|n'est pas entré en matière|irrecevable|inammissibile|Nichteintreten", t, re.I) and \
            not re.search(r"abgewiesen|rejeté|respinto", t, re.I):
        return "inadmissible"
    if re.search(r"gegenstandslos|abgeschrieben|rayée? du rôle|stralciat|sans objet", t, re.I):
        return "moot"
    if re.search(r"\bgutgeheissen|\badmis\b|\baccolto|\bgutgeheißen", t, re.I):
        return "admitted"
    if re.search(r"abgewiesen|rejeté|respinto|rejette|weist .{0,60}ab\b", t, re.I):
        return "rejected"
    return None


def dispositive_main(dispositive: str) -> str:
    """The substantive items of the dispositive (before costs, compensation and notification)."""
    d = re.sub(r"\s+", " ", dispositive or "")
    items = re.split(r"\s(?=\d\.\s)", d)
    keep = []
    for it in items[:5]:
        if keep and re.search(r"Gerichtskosten|Parteientschädigung|frais judiciaires|dépens|spese giudiziarie|"
                              r"ripetibili|mitgeteilt|communiqué|comunicata", it):
            break
        keep.append(it)
    return " ".join(keep)


def dispositive_item1(dispositive: str) -> str:
    d = dispositive or ""
    m = re.search(r"(?s)(?:erkennt|prononce|pronuncia|verfügt|ordonne|decreta)[^:\n]*:?\s*1\.\s*(.*?)(?:\n\s*\n?\s*2\.\s|\Z)", d)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    return re.sub(r"\s+", " ", d[:400]).strip()


# ------------------------------------------------------------------ considerations / citations
CONSID_HEAD_RE = re.compile(r"(?m)^\s*(\d{1,2}(?:\.\d{1,2}){0,4})\.?(?=\s|$)")


def consideration_ids(considerations: str) -> set[str]:
    """All consideration numbers of the judgement ('1', '3.1', '5.2.1', ...)."""
    ids = set()
    for m in CONSID_HEAD_RE.finditer(considerations or ""):
        s = m.group(1)
        # headings are '3.' on its own line or '3.1.1. Text'; skip bare numbers that are list items in text
        ids.add(s)
    # keep only a consistent tree: every id's parent must exist (drops stray numbers like amounts)
    out = set()
    for s in sorted(ids, key=lambda x: [int(p) for p in x.split(".")]):
        parent = s.rsplit(".", 1)[0] if "." in s else None
        if parent is None or parent in out:
            out.add(s)
    return out


def _id_key(x: str) -> list[int]:
    return [int(p) for p in x.split(".")]


def consideration_sections(considerations: str, ids: set | None = None) -> dict[str, str]:
    """{'3.2': text of consideration 3.2 (incl. its sub-considerations), ...}.  Headings are the numbers
    found by consideration_ids at line start; a section runs to the next heading that is not its child."""
    t = considerations or ""
    ids = ids if ids is not None else consideration_ids(t)
    heads = []
    for m in CONSID_HEAD_RE.finditer(t):
        if m.group(1) in ids:
            heads.append((m.start(), m.group(1)))
    out: dict[str, str] = {}
    for i, (pos, cid) in enumerate(heads):
        end = len(t)
        for pos2, cid2 in heads[i + 1:]:
            if not (cid2 + ".").startswith(cid + ".") or cid2 == cid:
                end = pos2
                break
        out.setdefault(cid, t[pos:end])
    return out


_STOP = set("""aber alle allem also auch auf aus bei bereits dass dem den der des die dies diese dieser doch durch eine einem
einen einer eines ersten fall für gemäss hat hatte haben hier ihre ihrem ihren ihrer immer insbesondere jedoch kann kein
keine können mehr mit muss nach nicht noch nur oder ohne sein seine seinem seinen seiner sich sind so sowie über und
unter vom von vor war wenn werden wird wurde zum zur zwischen avec aussi autre avait cela cette dans des donc elle est
être fait leur lors mais même ne pas par peut plus pour que qui sans selon ses son sont sur une aux ces ont été entre
ainsi encore dont alors toutefois effet cas lequel laquelle lesquels della delle degli dalla nella sono come anche più
essere stato loro questa questo""".split())


def content_tokens(text: str) -> set[str]:
    toks = re.findall(r"[a-zäöüàâçéèêëîïôûùœ]{4,}", (text or "").lower())
    return {w[:7] for w in toks if w not in _STOP}   # crude stemming by prefix


def ref_support(statement: str, sections: dict[str, str], ref: str) -> tuple[float, str | None, float]:
    """How well consideration `ref` supports `statement` (same language as the judgement).
    Returns (score of ref, best-scoring other consideration id, its score). Score = share of the
    statement's content words found in the section."""
    st = content_tokens(statement)
    if not st:
        return 0.0, None, 0.0
    scores = {cid: len(st & content_tokens(txt)) / len(st) for cid, txt in sections.items()}
    own = scores.get(ref, 0.0)
    if not scores:
        return own, None, 0.0
    # a parent's text contains its children's, so it always scores at least as high: take the deepest
    # section within 0.1 of the best score (sub-considerations are what lawyers cite)
    top = max(scores.values())
    best = max((k for k in scores if scores[k] >= top - 0.1), key=lambda k: (len(k.split(".")), scores[k]))
    return own, best, scores[best]


REF_RE = re.compile(
    r"\b(E\.|Erw\.|Erwägung(?:en)?|consid\.|considérants?|consid(?:érant)?s?)\s*"
    r"(\d{1,2}(?:\.\d{1,2}){0,4}[a-z]?(?:\s*(?:,|und|et|bis|à|-|–|sowie|ainsi que)\s*\d{1,2}(?:\.\d{1,2}){0,4}[a-z]?)*)")
_NUM_RE = re.compile(r"\d{1,2}(?:\.\d{1,2}){0,4}")


def cited_considerations(text: str) -> list[str]:
    """Consideration numbers a summary cites, e.g. '(E. 4.3.2 und 4.3.3)' -> ['4.3.2', '4.3.3'].
    Refs that belong to another cited decision ('BGE 145 V 57 E. 4.2', 'arrêt 8C_1/2024 consid. 3') are skipped."""
    out = []
    for m in REF_RE.finditer(text or ""):
        before = text[max(0, m.start() - 40):m.start()]
        if re.search(r"(BGE|ATF|DTF)\s+\d+\s+[IV]+\s+\d+\s*$|\d+[A-Z]_\d+/\d{4}[^()]{0,25}$", before):
            continue
        out += _NUM_RE.findall(m.group(2))
    seen, res = set(), []
    for x in out:
        if x not in seen:
            seen.add(x); res.append(x)
    return res


LAWS = {  # canonical key -> (de, fr, it)
    "UVG": ("UVG", "LAA", "LAINF"), "UVV": ("UVV", "OLAA", "OAINF"), "ATSG": ("ATSG", "LPGA", "LPGA"),
    "ATSV": ("ATSV", "OPGA", "OPGA"), "IVG": ("IVG", "LAI", "LAI"), "IVV": ("IVV", "RAI", "OAI"),
    "BGG": ("BGG", "LTF", "LTF"), "BV": ("BV", "Cst.", "Cost."), "EMRK": ("EMRK", "CEDH", "CEDU"),
    "VVG": ("VVG", "LCA", "LCA"), "KVG": ("KVG", "LAMal", "LAMal"), "KLV": ("KLV", "OPAS", "OPre"),
    "VG": ("VG", "LRCF", "LResp"), "AHVG": ("AHVG", "LAVS", "LAVS"), "AHVV": ("AHVV", "RAVS", "OAVS"),
    "BVG": ("BVG", "LPP", "LPP"), "ZGB": ("ZGB", "CC", "CC"), "OR": ("OR", "CO", "CO"),
    "VwVG": ("VwVG", "PA", "PA"), "ELG": ("ELG", "LPC", "LPC"), "AVIG": ("AVIG", "LACI", "LADI"),
    "MVG": ("MVG", "LAM", "LAM"), "StGB": ("StGB", "CP", "CP"), "SVG": ("SVG", "LCR", "LCStr"),
    "VUV": ("VUV", "OPA", "OPI"), "BZP": ("BZP", "PCF", "PC"), "ZPO": ("ZPO", "CPC", "CPC"),
    "EOG": ("EOG", "LAPG", "LIPG"), "FZG": ("FZG", "LFLP", "LFLP"), "ArG": ("ArG", "LTr", "LL"),
}
ABBR2LAW = {}
for _k, _v in LAWS.items():
    for _i, _a in enumerate(_v):
        ABBR2LAW.setdefault(_a, _k)
_ABBR_ALT = "|".join(sorted({re.escape(a) for v in LAWS.values() for a in v}, key=len, reverse=True))
ART_RE = re.compile(r"\b[Aa]rt(?:s|ikel|icle|icolo)?\.?\s*(\d{1,3}[a-z]?(?:bis|ter|quater|quinquies)?)\b"
                    r"((?:[^.;()\n]|\.(?=\s*\d)|(?<=Abs)\.|(?<=al)\.|(?<=lit)\.|(?<=let)\.|(?<=Bst)\.|(?<=cpv)\.|(?<=ch)\.|(?<=Ziff)\.){0,45}?)"
                    r"(?<![A-Za-z])(" + _ABBR_ALT + r")(?![A-Za-z])")


def cited_articles(text: str) -> list[tuple[str, str]]:
    """[(article number, canonical law), ...] e.g. 'Art. 6 Abs. 2 UVG' -> ('6', 'UVG'); 'art. 39 LAA, 50 OLAA'
    yields ('39','UVG') (the second one is caught by a follow-up pattern)."""
    out = []
    t = re.sub(r"\s+", " ", text or "")
    for m in ART_RE.finditer(t):
        out.append((m.group(1), ABBR2LAW[m.group(3)]))
        # trailing ', 50 OLAA' / 'und 50 UVV'
        tail = t[m.end():m.end() + 30]
        m2 = re.match(r"\s*(?:,|und|et|e)\s*(\d{1,3}[a-z]?)\s+(" + _ABBR_ALT + r")(?![A-Za-z])", tail)
        if m2:
            out.append((m2.group(1), ABBR2LAW[m2.group(2)]))
    seen, res = set(), []
    for x in out:
        if x not in seen:
            seen.add(x); res.append(x)
    return res


def article_in_source(art: tuple[str, str], source_text: str) -> bool:
    num, law = art
    abbrs = "|".join(re.escape(a) for a in LAWS.get(law, (law,)))
    pat = re.compile(r"(?:\b|(?<=\ba))[Aa]rt(?:s|ikel|icle|icolo)?\.?\s*(?:\d{1,3}[a-z]*\s*(?:[^.;\n]|\.(?=\s*\d)){0,40}?(?:,|und|et|e)\s*)?"
                     + re.escape(num) + r"(?![0-9])(?:[^;\n]){0,60}?(?<![A-Za-z])(?:" + abbrs + r")(?![A-Za-z])")
    return bool(pat.search(re.sub(r"\s+", " ", source_text)))


# ------------------------------------------------------------------ amounts / percentages / dates
def _norm_num(s: str) -> str:
    s = s.replace("'", "").replace("’", "").replace(" ", "").replace(" ", "").replace(" ", "")
    s = re.sub(r"[.,][-–]+$", "", s).rstrip(".-–")
    if re.fullmatch(r"\d+[.,]\d{1,2}", s):
        a, b = re.split(r"[.,]", s)
        b = b.rstrip("0")
        return a + ("." + b if b else "")
    return s.replace(",", "").replace(".", "")


AMOUNT_RE = re.compile(r"(?:CHF|[Ff]r\.|francs?|franchi|Franken)\s*(\d[\d'’ .,]*\d|\d)"   # 'fr. 65'298.-' (it/fr)
                       r"|(\d[\d'’ .,]*\d|\d)\s*(?:CHF|Fr\.|fr\.|francs|Franken)")   # '78'000 fr.' in French judgements
PCT_RE = re.compile(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:%|Prozent|pour cent|per cento)")


_CENTIMES_RE = re.compile(r"(\d{1,3}(?:['’ ]\d{3})+|\d+)\s*fr\.\s*(\d{2})\b(?![.,'’]\d)")   # '16'751 fr. 65'


def amounts(text: str) -> set[str]:
    out = {_norm_num(m.group(1)) + "." + m.group(2).rstrip("0") if m.group(2) != "00" else _norm_num(m.group(1))
           for m in _CENTIMES_RE.finditer(text or "")}
    out = {x.rstrip(".") for x in out}
    for m in AMOUNT_RE.finditer(text or ""):
        v = _norm_num(m.group(1) or m.group(2))
        if v and v not in {"0"}:
            out.add(v)
    return out


def percents(text: str) -> set[str]:
    return {_norm_num(m.group(1)) for m in PCT_RE.finditer(text or "")}


_MONTH_ALT = "|".join(sorted(_MONTH_IX, key=len, reverse=True))
DATE_RE = re.compile(r"\b(\d{1,2})(?:\.|\s?er|°)?\s+(" + _MONTH_ALT + r")\s+(\d{4})\b", re.I)   # '1 er mars 2023' 
NUMDATE_RE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b")


def dates(text: str) -> set[str]:
    out = set()
    for m in DATE_RE.finditer(text or ""):
        mo = _MONTH_IX.get(m.group(2).lower())
        if mo:
            out.add(f"{m.group(3)}-{mo:02d}-{int(m.group(1)):02d}")
    for m in NUMDATE_RE.finditer(text or ""):
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        if 1 <= mo <= 12 and 1 <= d <= 31:
            out.add(f"{y}-{mo:02d}-{d:02d}")
    return out


# ------------------------------------------------------------------ the record
@dataclass
class Source:
    id: str
    case_number: str
    decision_date: str | None
    language: str
    title: str                 # bger subject line, e.g. 'Unfallversicherung (Kausalzusammenhang)'
    header: str
    facts: str
    considerations: str
    dispositive: str
    full_text: str
    starred: bool = False
    appellant: str = "unknown"   # suva | iv | insurer | insured | company | other | unknown
    respondent: str = "unknown"
    suva_party: bool = False
    lower_court: str = ""
    outcome: str | None = None
    outcome_text: str = ""
    dispositive_main: str = ""   # substantive dispositive items (remands are often in item 2 or 3)
    remand: bool = False
    judges: int = 3
    insurer_name: str = ""       # 'Suva' or the private insurer's name as written in the header
    insured_gender: str = ""     # 'f' | 'm' | '' (unknown)
    branch: str = ""             # 'uv' accident | 'mv' military | 'iv' invalidity | '' (from the bger subject line)
    partly_inadmissible: bool = False   # 'abgewiesen, soweit darauf einzutreten ist' / 'dans la mesure où il est recevable'
    consid_ids: set = field(default_factory=set)
    articles: list = field(default_factory=list)
    _amounts: set = field(default_factory=set)
    _percents: set = field(default_factory=set)
    _dates: set = field(default_factory=set)

    @property
    def body(self) -> str:
        return "\n\n".join(x for x in (self.header, self.facts, self.considerations, self.dispositive) if x) \
            or self.full_text

    def text_for_prompt(self, max_chars: int = 140_000) -> str:
        t = self.body
        if len(t) <= max_chars:
            return t
        keep = max_chars // 2
        return t[:keep] + "\n\n[...]\n\n" + t[-keep:]


def load(c, decision_id: str) -> Source:
    r = c.execute("SELECT * FROM decisions WHERE id=?", (decision_id,)).fetchone()
    if r is None:
        raise KeyError(f"decision {decision_id!r} not found")
    r = dict(r)
    full = r.get("full_text") or ""
    header = r.get("header") or ""
    considerations = r.get("considerations") or ""
    dispositive = r.get("dispositive") or ""
    facts = r.get("facts") or ""
    if full and not (considerations and dispositive):  # hand-added decision: split the pasted text
        sp = split_full_text(full)
        header = header or sp["header"]
        facts = facts or sp["facts"]
        considerations = considerations or sp["considerations"] or full
        dispositive = dispositive or sp["dispositive"]
    lang = (r.get("language") or "").lower() or _guess_lang(full)
    case = r.get("case_number")
    if not case:
        m = re.search(r"\b(\d{1,2}[A-Z])_(\d{1,4})/(\d{4})\b", (header or full)[:3000])
        case = m.group(0) if m else r["id"]
    s = Source(id=r["id"], case_number=case, decision_date=r.get("decision_date") or header_date(header or full),
               language=lang, title=r.get("title") or "", header=header, facts=facts,
               considerations=considerations, dispositive=dispositive, full_text=full,
               starred=bool(r.get("starred")))
    app, resp = _party_block(header)
    s.appellant, s.respondent = _who(app), _who(resp)
    s.suva_party = bool(SUVA_RE.search(app + "\n" + resp))
    s.lower_court = _lower_court(header)
    s.insurer_name, s.insured_gender = _insurer_and_gender(app, resp, s.facts, s.considerations)
    item = dispositive_item1(dispositive) if dispositive else ""
    s.outcome_text = item
    s.outcome = classify_outcome(item)
    s.dispositive_main = dispositive_main(dispositive) if dispositive else item
    s.remand = bool(re.search(r"zurückgewiesen|renvoyée?|rinviat", s.dispositive_main))
    s.partly_inadmissible = bool(re.search(r"soweit (?:darauf )?einzutreten ist|soweit (?:darauf )?eingetreten wird|"
                                           r"dans la mesure où (?:il|elle) est recevable|"
                                           r"nella misura in cui (?:è )?ammissibile", item))
    s.branch = branch_of(s.title)
    comp = re.search(r"(Besetzung|Composition|Composizione)\s*\n(.*?)\n\s*(Verfahrensbeteiligte|Participants|Partecipanti|Parti)\b",
                     header, re.S)
    if comp:
        names = re.split(r"Gerichtsschreiber|Greffi|Cancellier", comp.group(2))[0]
        names = re.sub(r"^.*?(Juges fédéra\w*|Giudici federali|Juge fédéra\w*)", "", names, flags=re.S)
        names = re.sub(r"Bundesrichter(?:in)?|Präsident(?:in)?|Président(?:e)?|Presidente|Juge présidant|"
                       r"nebenamtliche[rn]?|suppléant\w*|supplente|\b[Mm]mes?\b|\bMM?\.", "", names)
        n = len([x for x in re.split(r",|\bund\b|\bet\b|\be\b|\n", names) if re.search(r"[A-ZÄÖÜ][a-zäöüéè]+", x)])
        s.judges = 5 if n >= 5 else 3
    s.consid_ids = consideration_ids(considerations)
    src = s.body
    s.articles = cited_articles(src)
    s._amounts, s._percents, s._dates = amounts(src), percents(src), dates(src)
    return s


_FACTS_MARK = re.compile(r"\n\s*(?:Sachverhalt|Faits|Fatti)\s*:?\s*\n")
_CONSID_MARK = re.compile(r"\n\s*(?:Erwägungen?|Considérant en droit|En droit|Considérants?|Diritto|Considerandi)\s*:?\s*\n")
_DISP_MARK = re.compile(r"\n\s*(?:Demnach (?:erkennt|verfügt) (?:das|die) [^\n:]{0,40}|Par ces motifs,[^\n:]{0,60}|"
                        r"Per questi motivi,[^\n:]{0,60})\s*:")


def split_full_text(full: str) -> dict:
    """Split a pasted judgement into header / facts / considerations / dispositive by the standard BGer
    section markers; missing markers leave the corresponding part empty."""
    t = "\n" + (full or "")
    mf, mc = _FACTS_MARK.search(t), _CONSID_MARK.search(t)
    md = None
    for md in _DISP_MARK.finditer(t):
        pass                                     # last match: the dispositive is at the end
    end_c = md.start() if md else len(t)
    out = {"header": "", "facts": "", "considerations": "", "dispositive": t[md.start():].strip() if md else ""}
    if mc:
        out["considerations"] = t[mc.end():end_c].strip()
    if mf and (not mc or mf.start() < mc.start()):
        out["header"] = t[:mf.start()].strip()
        out["facts"] = t[mf.end():(mc.start() if mc else end_c)].strip()
    elif mc:
        out["header"] = t[:mc.start()].strip()
    return out


def _insurer_and_gender(app: str, resp: str, facts: str, consid: str) -> tuple[str, str]:
    name = ""
    for block in (app, resp):
        if SUVA_RE.search(block):
            name = "Suva"; break
        if block and not IV_RE.search(block) and INSURER_RE.search(block.split("\n")[0]) and "_____" not in block.split("\n")[0]:
            name = block.split("\n")[0].split(",")[0].strip(); break
    gender = ""
    for block in (app, resp):
        if "_____" in block.split("\n")[0] and not re.search(r"\b(AG|SA|Sàrl|GmbH|Sagl)\b", block.split("\n")[0]):
            # (Italian 'ricorrente' / 'opponente' are epicene: decided from the facts below)
            if re.search(r"Beschwerdeführerin|Beschwerdegegnerin|recourante|intimée", block):
                # feminine role noun -> woman (Beschwerdeführerin is also used for companies, excluded above)
                gender = "f"
            elif re.search(r"Beschwerdeführer\b|Beschwerdegegner\b|recourant\b|intimé\b", block):
                gender = "m"
    if not gender:
        # count the gendered forms ('nata nel 1985', "l'assicurata" vs 'nato', "l'assicurato"; DE / FR likewise)
        t = (facts or "")[:4000] + "\n" + (consid or "")[:3000]
        f_n = len(re.findall(r"\bnée\b|\bgeborene\b|\bdie Versicherte\b|\bl['’]assurée\b|\bassicurata\b|\bnata\b|"
                             r"\bpatrocinata\b", t))
        m_n = len(re.findall(r"\bné\b|\bgeborener?\b|\bder Versicherte\b|\bl['’]assuré\b(?!e)|\bassicurato\b|\bnato\b|"
                             r"\bpatrocinato\b", t))
        if f_n > m_n:
            gender = "f"
        elif m_n > f_n:
            gender = "m"
    return name, gender


_LETTER = re.compile(r"(?m)^\s*([A-H])\.(?:([a-z])\.)?(?=\s)")


def procedural_history(facts: str) -> dict[str, str]:
    """Verbatim procedural paragraphs of the facts, by the court's own lettering: the last part of A. (the
    administrative decision under appeal), of B. (the cantonal judgement; after an earlier remand B. holds several
    rounds, the last one is the judgement under appeal) and the start of C. (who appealed, asking for what).
    Given to the writers word for word: who decided what is where the summaries went wrong most often."""
    t = facts or ""
    heads = [(m.start(), m.group(1)) for m in _LETTER.finditer(t)]
    parts: dict[str, str] = {}
    for i, (pos, letter) in enumerate(heads):
        end = next((p2 for p2, l2 in heads[i + 1:] if l2 != letter), len(t))
        if letter not in parts:
            parts[letter] = t[pos:end]
    clip_tail = lambda x, n: re.sub(r"\s+", " ", x).strip()[-n:].split(" ", 1)[-1] if len(re.sub(r"\s+", " ", x).strip()) > n \
        else re.sub(r"\s+", " ", x).strip()
    out = {}
    if parts.get("A"):
        out["insurer"] = clip_tail(parts["A"], 650)
    if parts.get("B"):
        out["cantonal"] = clip_tail(parts["B"], 800)
    if parts.get("C"):
        c = re.sub(r"\s+", " ", parts["C"]).strip()
        out["appeal"] = c[:450].rsplit(" ", 1)[0] if len(c) > 450 else c
    return out


def branch_of(title: str) -> str:
    t = title or ""
    if re.search(r"Militärversicherung|[Aa]ssurance militaire|[Aa]ssicurazione militare", t):
        return "mv"
    if re.search(r"Unfallversicherung|[Aa]ssurance-accidents|[Aa]ssicurazione contro gli infortuni", t):
        return "uv"
    if re.search(r"Invalidenversicherung|[Aa]ssurance-invalidité|[Aa]ssicurazione per l['’]invalidità", t):
        return "iv"
    return ""


_LOWER_SUBJ = re.compile(
    r"^\s*[\d.]+\s+(?:[\wÀ-ÿ'’,]+\s+){0,6}?(?:[Dd]ie Vorinstanz|[Dd]as kantonale Gericht|[Dd]as Kantonsgericht|"
    r"[Dd]as Versicherungsgericht|[Dd]ie Beschwerdeführerin|[Dd]er Beschwerdeführer|[Dd]ie Beschwerdegegnerin|"
    r"[Dd]er Beschwerdegegner|[Ll]a cour cantonale|[Ll]e tribunal cantonal|[Ll]a juridiction cantonale|"
    r"[Ll]es premiers juges|[Ll]es juges cantonaux|[Ll]['’]instance (?:précédente|cantonale|inférieure)|[Ll]e recourant|"
    r"[Ll]a recourante|[Ll]['’]intimée?\b|[Ll]a Corte cantonale|[Ii]l Tribunale cantonale|[Ii] primi giudici|"
    r"[Ii]l ricorrente|[Ll]a ricorrente|[Ll]['’]opponente)")
_REPORTING = re.compile(r"\b(?:erwog|erwägt|hielt (?:fest|dafür)|stellte (?:[^.]{0,80})?fest|kam (?:[^.]{0,40})?zum Schluss|"
                        r"gelangte zum Ergebnis|rügt|rügte|macht(?:e)? (?:[^.]{0,60})?geltend|bringt (?:[^.]{0,60})?vor|"
                        r"brachte (?:[^.]{0,60})?vor|wirft (?:[^.]{0,80})?vor|beanstandet|bestreitet|"
                        r"a relevé|a retenu|ont retenu|a considéré|ont considéré|a estimé|ont estimé|a jugé|ont jugé|"
                        r"ont arrêté|a arrêté|a constaté|ont constaté|a confirmé|ont confirmé|a nié|ont nié|"
                        r"soutient|fait valoir|reproche|conteste|invoque|se prévaut|allègue|"
                        r"ha ritenuto|hanno ritenuto|sostiene|fa valere|rimprovera|contesta)\b")
_EVALUATIVE = re.compile(r"zu Recht|zu Unrecht|nicht zu beanstanden|willkürlich|bundesrechtswidrig|Bundesrecht verletzt|"
                         r"zutreffend|verkannt|à tort|à juste titre|a violé|n['’]a pas violé|arbitraire|correctement|"
                         r"de manière convaincante|a omis|a méconnu|a ignoré|a retenu à bon droit|a torto|a ragione|arbitrari")


def lower_voice(section_text: str) -> bool:
    """True if a consideration opens by setting out what the cantonal court held or what a party argues
    ('4.1. La juridiction cantonale a relevé …', '4.2. Im Wesentlichen erwog die Vorinstanz …', '5.1. Die
    Beschwerdeführerin wirft der Vorinstanz … vor'), i.e. not where the Federal Court states its own holding.
    Only the consideration's own opening counts (not a child's), and a first sentence that evaluates the lower
    court ('à tort', 'zu Recht', 'willkürlich', 'a violé …') is the Federal Court speaking."""
    t = re.sub(r"\s+", " ", section_text or "").strip()
    head = re.match(r"[\d.]+\s*", t)
    own = t
    if head:
        num = head.group(0).strip().rstrip(".")
        child = re.search(r"\s" + re.escape(num) + r"\.\d+\.?\s", t[len(head.group(0)):])
        if child:
            own = t[:len(head.group(0)) + child.start()]
    if len(own) < 25:
        return False
    first = re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ý])", own[len(head.group(0)) if head else 0:], maxsplit=1)[0]
    return bool(_LOWER_SUBJ.search(own[:200]) and _REPORTING.search(first)) and not _EVALUATIVE.search(first) \
        and not re.search(r"Bundesgericht|Tribunal fédéral|Tribunale federale", first)


# ------------------------------------------------------------------ verbatim quotes
def _qnorm(text: str) -> list[str]:
    t = (text or "").lower().replace("’", "'").replace("«", " ").replace("»", " ").replace('"', " ")
    return re.findall(r"[a-zà-ÿœ0-9]+", t)


def _shingles(tokens: list[str], n: int = 4) -> set[tuple]:
    return {tuple(tokens[i:i + n]) for i in range(max(0, len(tokens) - n + 1))}


def quote_score(quote: str, text: str) -> float:
    """Share of the quote's 4-word shingles that occur in `text` (1.0 = verbatim, allowing for punctuation)."""
    q = _qnorm(quote)
    if len(q) < 4:
        return 0.0
    qs = _shingles(q)
    return len(qs & _shingles(_qnorm(text))) / len(qs) if qs else 0.0


def locate_quote(quote: str, sections: dict[str, str], min_score: float = 0.7) -> tuple[str | None, float]:
    """The deepest consideration that contains `quote` (verbatim up to punctuation), or (None, best score)."""
    if not sections:
        return None, 0.0
    scores = {cid: quote_score(quote, txt) for cid, txt in sections.items()}
    top = max(scores.values())
    if top < min_score:
        return None, top
    best = max((k for k in scores if scores[k] >= top - 0.05), key=lambda k: (len(k.split(".")), scores[k]))
    return best, scores[best]


def _guess_lang(t: str) -> str:
    t = t[:5000].lower()
    scores = {"de": len(re.findall(r"\b(der|die|das|und|nicht)\b", t)),
              "fr": len(re.findall(r"\b(le|la|les|et|pas|des)\b", t)),
              "it": len(re.findall(r"\b(il|della|che|non|per)\b", t))}
    return max(scores, key=scores.get)


# Italian terms of art that the writers otherwise carry over (DE, FR); generic social-insurance vocabulary
IT_TERMS = [
    ("decisione su opposizione", "Einspracheentscheid", "décision sur opposition"),
    ("reddito da valido / reddito senza invalidità", "Valideneinkommen", "revenu sans invalidité"),
    ("reddito da invalido", "Invalideneinkommen", "revenu d'invalide"),
    ("indennità per menomazione dell'integrità (IMI)", "Integritätsentschädigung", "indemnité pour atteinte à l'intégrité"),
    ("indennità giornaliera", "Taggeld", "indemnité journalière"),
    ("rendita d'invalidità", "Invalidenrente", "rente d'invalidité"),
    ("nesso causale naturale / adeguato", "natürlicher / adäquater Kausalzusammenhang",
     "lien de causalité naturelle / adéquate"),
    ("Tribunale cantonale delle assicurazioni", "kantonales Versicherungsgericht", "tribunal cantonal des assurances"),
    ("Ufficio AI", "IV-Stelle", "office AI"),
    ("INSAI", "Suva", "Suva"),
    ("ricorrente / opponente", "Beschwerdeführer(in) / Beschwerdegegner(in)", "recourant(e) / intimé(e)"),
    ("deduzione (dal reddito statistico)", "Abzug", "abattement"),
    ("parallelismo dei redditi", "Parallelisierung der Vergleichseinkommen", "parallélisme des revenus"),
    ("lacuna propria / silenzio qualificato", "echte Lücke / qualifiziertes Schweigen", "lacune proprement dite / silence qualifié"),
    ("rilevazione svizzera della struttura dei salari (RSS)", "LSE", "ESS"),
    ("Ufficio federale della sanità pubblica (UFSP)", "Bundesamt für Gesundheit (BAG)", "Office fédéral de la santé publique (OFSP)"),
]


def italian_hint(lang: str) -> str:
    i = 1 if lang == "de" else 2
    laws = [("OAI", "IVV", "RAI"), ("LAINF", "UVG", "LAA"), ("OAINF", "UVV", "OLAA"), ("LPGA", "ATSG", "LPGA"),
            ("LAI", "IVG", "LAI"), ("LTF", "BGG", "LTF"), ("Cost.", "BV", "Cst.")]
    arrow = " → "
    return ", ".join(f"{x[0]}{arrow}{x[i]}" for x in laws if x[0] != x[i]) + "; " + \
        ", ".join(f"«{t[0]}»{arrow}{t[i]}" for t in IT_TERMS[:3])


def eckdaten(s: Source, lang: str) -> str:
    """Key facts block for the writer prompt, in the target language."""
    who = {
        "de": {"suva": "die Suva", "iv": "die IV-Stelle", "insurer": "ein (privater) Unfallversicherer",
               "insured": "die versicherte Person", "company": "ein Unternehmen", "other": "eine andere Partei",
               "unknown": "unbekannt"},
        "fr": {"suva": "la Suva", "iv": "l'office AI", "insurer": "un assureur-accidents (privé)",
               "insured": "la personne assurée", "company": "une entreprise", "other": "une autre partie",
               "unknown": "inconnu"},
    }[lang]
    out_lbl = {"de": {"rejected": "Beschwerde abgewiesen", "admitted": "Beschwerde gutgeheissen",
                      "partially_admitted": "Beschwerde teilweise gutgeheissen",
                      "inadmissible": "Nichteintreten auf die Beschwerde", "moot": "Verfahren abgeschrieben",
                      None: "siehe Dispositiv"},
               "fr": {"rejected": "recours rejeté", "admitted": "recours admis",
                      "partially_admitted": "recours partiellement admis", "inadmissible": "recours irrecevable",
                      "moot": "cause rayée du rôle", None: "voir le dispositif"}}[lang]
    if lang == "de":
        lines = [f"Geschäftsnummer: {s.case_number}", f"Urteilsdatum: {fmt_date(s.decision_date, 'de')}",
                 f"Sprache des Urteils: {s.language}", f"Gegenstand: {s.title}",
                 f"Beschwerdeführer vor Bundesgericht: {who[s.appellant]}",
                 f"Beschwerdegegner: {who[s.respondent]}",
                 f"Vorinstanz: {s.lower_court or 'siehe Urteil'}",
                 f"Ergebnis laut Dispositiv: {out_lbl[s.outcome]}"
                 f"{', soweit darauf einzutreten ist' if s.partly_inadmissible else ''}"
                 f"{' (mit Rückweisung)' if s.remand else ''} — «{s.dispositive_main[:600]}»",
                 f"Besetzung: {'Fünferbesetzung (Fünfer-Entscheid)' if s.judges == 5 else 'Dreierbesetzung'}"]
        if s.branch == "mv":
            lines.append("Rechtsgebiet: Militärversicherung (MVG), von der Suva geführt. Anwendbar ist das MVG, nicht das "
                         "UVG: «die Militärversicherung» schreiben, nicht «der Unfallversicherer»; Art. … MVG zitieren.")
        if s.insured_gender:
            lines.append("Versicherte Person: " + ("weiblich («die Versicherte»)" if s.insured_gender == "f"
                                                    else "männlich («der Versicherte»)"))
        ph = procedural_history(s.facts)
        if ph:
            lines.append("Prozessgeschichte im Wortlaut des Urteils (Sachverhalt; massgebend dafür, wer was entschieden hat):")
            for k, lbl in (("insurer", "Verwaltung / Versicherer (Ende von A.)"), ("cantonal", "Vorinstanz (B.)"),
                           ("appeal", "Beschwerde ans Bundesgericht (C.)")):
                if ph.get(k):
                    lines.append(f"  {lbl}: «{ph[k]}»")
        if s.language == "it":
            lines.append("Das Urteil ist italienisch: alle Gesetzesabkürzungen und Fachbegriffe deutsch, nie italienisch ("
                         + italian_hint("de") + ").")
        if s.insurer_name == "Suva" and s.branch == "mv":
            pass
        elif s.insurer_name == "Suva":
            lines.append("Unfallversicherer im Verfahren: die Suva («die Suva», «der Suvaarzt»).")
        elif s.insurer_name:
            lines.append(f"Unfallversicherer im Verfahren: {s.insurer_name} — NICHT die Suva. Nicht «Suva»/«Suvaarzt» "
                         "schreiben, sondern «der Unfallversicherer», «der beratende Arzt des Unfallversicherers».")
        elif not s.suva_party:
            lines.append("Die Suva ist nicht Partei — nicht «Suva»/«Suvaarzt» schreiben.")
        if s.starred:
            lines.append("Zur Publikation in der amtlichen Sammlung vorgesehen (BGE).")
    else:
        lines = [f"Numéro de la cause : {s.case_number}", f"Date de l'arrêt : {fmt_date(s.decision_date, 'fr')}",
                 f"Langue de l'arrêt : {s.language}", f"Objet : {s.title}",
                 f"Recourant devant le TF : {who[s.appellant]}", f"Intimé : {who[s.respondent]}",
                 f"Instance précédente : {s.lower_court or 'voir arrêt'}",
                 f"Issue selon le dispositif : {out_lbl[s.outcome]}"
                 f"{' dans la mesure où il est recevable' if s.partly_inadmissible else ''}"
                 f"{' (avec renvoi)' if s.remand else ''} — « {s.dispositive_main[:600]} »",
                 f"Composition : {'à cinq juges (décision à cinq)' if s.judges == 5 else 'à trois juges'}"]
        if s.branch == "mv":
            lines.append("Domaine : assurance militaire (LAM), gérée par la Suva. C'est la LAM qui s'applique, non la LAA : "
                         "écrire « l'assurance militaire », non « l'assureur-accidents » ; citer les art. … LAM.")
        if s.insured_gender:
            lines.append("Personne assurée : " + ("femme (« l'assurée »)" if s.insured_gender == "f"
                                                   else "homme (« l'assuré »)"))
        ph = procedural_history(s.facts)
        if ph:
            lines.append("Procédure, dans les termes de l'arrêt (faits ; fait foi pour savoir qui a décidé quoi) :")
            for k, lbl in (("insurer", "Administration / assureur (fin de A.)"), ("cantonal", "Juridiction cantonale (B.)"),
                           ("appeal", "Recours au Tribunal fédéral (C.)")):
                if ph.get(k):
                    lines.append(f"  {lbl} : « {ph[k]} »")
        if s.language == "it":
            lines.append("L'arrêt est en italien : toutes les abréviations des lois et tous les termes juridiques en "
                         "français, jamais en italien (" + italian_hint("fr") + ").")
        if s.insurer_name == "Suva" and s.branch == "mv":
            pass
        elif s.insurer_name == "Suva":
            lines.append("Assureur-accidents dans la procédure : la Suva (« la Suva », « le médecin de la Suva »).")
        elif s.insurer_name:
            lines.append(f"Assureur-accidents dans la procédure : {s.insurer_name} — PAS la Suva. Ne pas écrire "
                         "« Suva » / « médecin de la Suva », mais « l'assureur-accidents », « le médecin-conseil de l'assureur ».")
        elif not s.suva_party:
            lines.append("La Suva n'est pas partie — ne pas écrire « Suva » / « médecin de la Suva ».")
        if s.starred:
            lines.append("Destiné à la publication aux ATF.")
    return "\n".join(lines)
