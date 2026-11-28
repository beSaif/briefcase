"""Split the considerations of a ruling into passages and tag the legal signal in each.

Passage = one numbered consideration (E. 5.3 …), merged with neighbours when short, windowed when long.
Per passage:
  interp    count of markers that the court interprets or changes the law
            (Auslegung, Wortlaut, Materialien, Praxisänderung, präzisieren, interprétation, travaux préparatoires …)
  articles  normalised article references with the law name mapped to German
            (Art. 20 Abs. 2ter LAA → "UVG 20 2ter" and "UVG 20"), so German and French rulings can be matched exactly
"""
import re

MIN_CHARS, MAX_CHARS, OVERLAP = 400, 2400, 300

# numbered consideration heading at line start: "5.", "5.3.", "5.3.1." (DE/FR/IT all use the same numbering)
HEADING = re.compile(r"\n(?=\d{1,2}(?:\.\d{1,2}){0,3}\.?\s)")

INTERP = re.compile(
    r"Auslegung|ausgelegt|Wortlaut|Materialien|Botschaft|teleologisch|systematisch|Gesetzeslücke|Sinn und Zweck|"
    r"Praxisänderung|Praxis (?:zu )?(?:ändern|präzisieren)|präzisier|bisher (?:noch )?nicht entschieden|offen ?gelassen|"
    r"grundsätzliche Bedeutung|in Abweichung|entgegen (?:der|dem)|"
    r"interprétation|interpréter|lettre de la loi|texte légal|travaux préparatoires|message du Conseil fédéral|téléologique|"
    r"lacune|changement de jurisprudence|précis(?:er|é) (?:la|sa) jurisprudence|pas encore tranché|laissé indécis|"
    r"question juridique de principe|"
    r"interpretazione|tenore letterale|materiali legislativi|lacuna|cambiamento di giurisprudenza",
    re.I)

LAW_MAP = {  # FR / IT abbreviation → German abbreviation
    "LAA": "UVG", "LAINF": "UVG", "OLAA": "UVV", "OAINF": "UVV", "LPGA": "ATSG", "LAI": "IVG", "RAI": "IVV",
    "OAI": "IVV", "LTF": "BGG", "Cst": "BV", "LAM": "MVG", "LCA": "VVG", "LAVS": "AHVG", "OPGA": "ATSV",
}
LAWS = "UVG|UVV|ATSG|ATSV|IVG|IVV|BGG|BV|MVG|VVG|AHVG|" + "|".join(LAW_MAP)
ART = re.compile(
    r"\b[Aa]rt\.?\s*(\d+[a-z]*)"                                              # article number (20, 26bis)
    r"(?:\s*(?:Abs\.|al\.|cpv\.)\s*(\d+[a-z]*))?"                          # paragraph (Abs. 2ter / al. 2ter)
    r"(?:\s*(?:lit\.|Bst\.|let\.)\s*[a-z])?"                              # letter, ignored
    r"(?:\s*(?:und|et|e|,)\s*\d+[a-z]*)*"                                  # ", 3 und 4", ignored
    r"\s*(?:der|des|de la|du|de l'|della|dell')?\s*(" + LAWS + r")\b")


def articles(text):
    out = set()
    for art, para, law in ART.findall(text):
        law = LAW_MAP.get(law, law)
        out.add(f"{law} {art}")
        if para:
            out.add(f"{law} {art} {para}")
    return out


def split_passages(cons):
    parts = [p.strip() for p in HEADING.split("\n" + (cons or "")) if p.strip()]
    merged, buf = [], ""
    for p in parts:
        buf = f"{buf}\n{p}".strip() if buf else p
        if len(buf) >= MIN_CHARS:
            merged.append(buf)
            buf = ""
    if buf:
        if merged and len(buf) < MIN_CHARS:
            merged[-1] = merged[-1] + "\n" + buf
        else:
            merged.append(buf)
    out = []
    for p in merged:
        if len(p) <= MAX_CHARS:
            out.append(p)
        else:
            step = MAX_CHARS - OVERLAP
            out += [p[i:i + MAX_CHARS] for i in range(0, len(p) - OVERLAP, step)]
    return out


def label(passage):
    """Short handle for a passage: its leading consideration number, e.g. 'E. 5.3'."""
    m = re.match(r"(\d{1,2}(?:\.\d{1,2}){0,3})", passage)
    return f"E. {m.group(1)}" if m else "E. ?"


def passages_for(d):
    rows = []
    for i, p in enumerate(split_passages(d.get("considerations") or "")):
        rows.append({"idx": i, "label": label(p), "text": p, "interp": len(INTERP.findall(p)), "articles": sorted(articles(p))})
    return rows
