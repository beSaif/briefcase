"""Deterministic evidence extracted from a judgement (no LLM).

Everything here is a cheap regex over the header / dispositive / full text, so it
runs on all ~8k decisions in a second and doubles as the "evidence chips" the UI
shows.  The legal area is derived from bger.ch's subject area *and* the title /
"Gegenstand" line, because decisions published after 30 June 2026 have no
subject area in our index.
"""
from __future__ import annotations

import math
import re

# ------------------------------------------------------------------ legal areas
AREAS: list[tuple[str, str, str, re.Pattern]] = [
    # key, label_de, label_fr, pattern over subject_area/title/Gegenstand
    ("uv", "Unfallversicherung", "assurance-accidents",
     re.compile(r"Unfallversicherung|Assurance[- ]accidents|infortuni|Berufskrankheit|maladie professionnelle", re.I)),
    ("mv", "Militärversicherung", "assurance militaire",
     re.compile(r"Militärversicherung|assurance militaire|assicurazione militare", re.I)),
    ("iv", "Invalidenversicherung", "assurance-invalidité",
     re.compile(r"Invalidenversicherung|Assurance[- ]invalidité|Assicurazione per l'invalidità|invalidità", re.I)),
    ("bv", "berufliche Vorsorge", "prévoyance professionnelle",
     re.compile(r"Berufliche Vorsorge|Prévoyance professionnelle|Previdenza professionale", re.I)),
    ("kv", "Krankenversicherung", "assurance-maladie",
     re.compile(r"Krankenversicherung|Assurance[- ]maladie|Assicurazione contro le malattie|obbligatoria delle cure", re.I)),
    ("ahv", "AHV", "AVS",
     re.compile(r"Alters- und Hinterlassenen|vieillesse et survivants|vecchiaia e per i superstiti", re.I)),
    ("alv", "Arbeitslosenversicherung", "assurance-chômage",
     re.compile(r"Arbeitslosenversicherung|Assurance[- ]chômage|disoccupazione", re.I)),
    ("el", "Ergänzungsleistungen", "prestations complémentaires",
     re.compile(r"Ergänzungsleistung|Prestations? complémentaires?|Prestazion[ei] complementar", re.I)),
    ("other_si", "übrige Sozialversicherung", "autre assurance sociale",
     re.compile(r"Erwerbsersatz|perte de gain|Familienzulage|allocations? familiale|Sozialhilfe|aide sociale|"
                r"assistenza sociale|soziale Sicherheit|sécurité sociale|sicurezza sociale|Sozialversicherung|"
                r"assurance sociale|assicurazione sociale", re.I)),
    ("priv_ins", "Privatversicherung (VVG)", "assurance privée (LCA)",
     re.compile(r"Versicherungsvertrag|contrat d'assurance|contratto d'assicurazione|Taggeldversicherung|"
                r"assurance perte de gain|Krankentaggeld|indemnités? journalières? (?:en cas de )?maladie|"
                r"Haftpflicht|responsabilité civile|responsabilità civile", re.I)),
]
SOCIAL = {"uv", "mv", "iv", "bv", "kv", "ahv", "alv", "el", "other_si"}

CHAMBERS = {
    "1C": ("I. öffentlich-rechtliche Abteilung", "Ire Cour de droit public"),
    "2C": ("II. öffentlich-rechtliche Abteilung", "IIe Cour de droit public"),
    "8C": ("IV. öffentlich-rechtliche Abteilung", "IVe Cour de droit public"),
    "9C": ("III. öffentlich-rechtliche Abteilung", "IIIe Cour de droit public"),
    "4A": ("I. zivilrechtliche Abteilung", "Ire Cour de droit civil"),
    "5A": ("II. zivilrechtliche Abteilung", "IIe Cour de droit civil"),
    "6B": ("I. strafrechtliche Abteilung", "Ire Cour de droit pénal"),
    "7B": ("II. strafrechtliche Abteilung", "IIe Cour de droit pénal"),
}


def chamber_label(ch: str | None, lang: str) -> str:
    ch = ch or ""
    if ch in CHAMBERS:
        return CHAMBERS[ch][0 if lang == "de" else 1]
    if ch.endswith("F"):
        return "Revisions-/Erläuterungsverfahren" if lang == "de" else "procédure de révision/interprétation"
    if ch.endswith("D"):
        return "subsidiäre Verfassungsbeschwerde" if lang == "de" else "recours constitutionnel subsidiaire"
    return f"Abteilung {ch}" if lang == "de" else f"cour {ch}"


# ------------------------------------------------------------------ text helpers
SUVA = re.compile(r"\bSuva\b|\bSUVA\b|Schweizerische Unfallversicherungsanstalt|Caisse nationale suisse d'assurance"
                  r"|\bCNA\b|Istituto nazionale svizzero di assicurazione|\bINSAI\b")
# Private insurers licensed for UVG / LAA business (and their usual spellings in party blocks).
INSURERS = re.compile(
    r"\b(AXA|Allianz|Zurich|Zürich Versicherung|Helvetia|Generali|Baloise|Bâloise|Basler|Mobiliar|Mobilière|Vaudoise|"
    r"Visana|Sanitas|CSS|Groupe Mutuel|Mutuel|SWICA|Concordia|Helsana|Sympany|Atupri|ÖKK|KPT|Emmental|Elips|Solida|"
    r"Smile|Elvia|Allianz Suisse|Versicherungs?[- ]?(Gesellschaft|AG|Genossenschaft)|Assurances?\s+SA|"
    r"compagnie d'assurances?|assicurazioni?\s+SA)\b")
UVG = re.compile(r"\b(UVG|UVV|LAA|OLAA|LAINF|OAINF)\b")
ATSG = re.compile(r"\b(ATSG|ATSV|LPGA|OPGA)\b")
IVG = re.compile(r"\b(IVG|IVV|LAI|RAI|LAI)\b")
VVG = re.compile(r"\b(VVG|LCA)\b")
UV_WORDS = re.compile(r"Unfallversicher|assurance-accidents|assureur-accidents|assureur LAA|Unfallbegriff|"
                      r"assicuratore infortuni|assicurazione contro gli infortuni", re.I)

_PARTY_START = re.compile(r"Verfahrensbeteiligte|Participants à la procédure|Parties|Parti(?:\s+in causa)?\b", re.I)
_PARTY_END = re.compile(r"\n\s*(Gegenstand|Objet|Oggetto)\b")
_AGAINST = re.compile(r"\n\s*(gegen|contre|contro)\s*\n", re.I)
_PANEL = re.compile(r"(Besetzung|Composition|Composizione)(.*?)(Gerichtsschreiber|Greffi|Cancellier|$)", re.S)
_ROLE = re.compile(r"\b(Präsident(?:in)?|Pr[ée]sident(?:e)?|Presidente|Bundesrichter(?:in|innen)?|"
                   r"Mmes?|MM\.?|M\.|les|Juges?|fédéra(?:l|ux|les?)|federal[ei]|Giudic[ei]|"
                   r"nebenamtliche[rn]?|suppléant(?:e)?s?|suppleente|als Einzelrichter(?:in)?|juge unique|"
                   r"giudice unico)\b", re.I)


def party_block(header: str) -> str:
    h = header or ""
    m = _PARTY_START.search(h)
    s = h[m.end():] if m else h
    e = _PARTY_END.search(s)
    return s[: e.start()] if e else s[:1500]


def gegenstand(header: str) -> str:
    m = re.search(r"\n\s*(Gegenstand|Objet|Oggetto)\s*\n(.*?)(?:,\s*\n|\n\s*\n)", header or "", re.S)
    return re.sub(r"\s+", " ", m.group(2)).strip() if m else ""


def panel_size(header: str) -> int:
    m = _PANEL.search(header or "")
    if not m:
        return 0
    t = _ROLE.sub(" ", m.group(2))
    parts = [p.strip(" .,;:\n") for p in re.split(r",|\bund\b|\bet\b|\be\b|\n", t)]
    return sum(1 for p in parts if re.search(r"[A-ZÄÖÜÉÈ][a-zäöüéèàç]", p or ""))


def area_of(d: dict) -> str:
    text = " | ".join(x for x in (d.get("subject_area"), d.get("title"), gegenstand(d.get("header") or "")) if x)
    for key, _, _, pat in AREAS:
        if pat.search(d.get("subject_area") or ""):
            return key
    for key, _, _, pat in AREAS:
        if pat.search(text):
            return key
    return "other"


def area_label(key: str, lang: str) -> str:
    for k, de, fr, _ in AREAS:
        if k == key:
            return de if lang == "de" else fr
    return "anderes Rechtsgebiet" if lang == "de" else "autre domaine"


def outcome(dispositive: str) -> str:
    t = dispositive or ""
    # first operative point decides (later points are costs)
    first = re.split(r"\n\s*2\.\s*\n", t, maxsplit=1)[0]
    # "partiellement admis dans la mesure où il n'est pas sans objet", "abgewiesen, soweit es nicht
    # gegenstandslos geworden ist": a ruling on the merits with a moot remainder. The verdict on the appeal
    # is the first sentence's main clause, so read the merits verb there before the moot / not-entered words.
    lead = re.split(r"(?<=[a-zà-ü\)])\.\s", re.sub(r"^\s*\D{0,80}?1\.\s*", "", first, count=1), maxsplit=1)[0]
    if re.search(r"(?:wird|werden|est|sont|è|sono)\s+(?:\S+\s+){0,2}?(?:teilweise gutgeheissen|partiellement admis|"
                 r"parzialmente accolt|gutgeheissen|admis|accolt|abgewiesen|rejetée?s?|respint)", lead, re.I) and \
            re.search(r"soweit|dans la mesure|nella misura", lead, re.I):
        first = re.sub(r"(?:soweit|dans la mesure|nella misura)[^,.]*", lambda m: re.sub(
            r"gegenstandslos|sans objet|eingetreten|einzutreten|irrecevable|inammissibile|stralciat", "", m.group(0),
            flags=re.I), lead, flags=re.I)
    if re.search(r"nicht eingetreten|n'est pas entré|irrecevable|inammissibile|non entra", first, re.I):
        return "nee"
    if re.search(r"abgeschrieben|rayée du rôle|stralciat|gegenstandslos|sans objet", first, re.I):
        return "moot"
    if re.search(r"teilweise gutgeheissen|partiellement admis|parzialmente accolto", first, re.I):
        return "partial"
    if re.search(r"gutgeheissen|est admis|sont admis|accolto|accolti", first, re.I):
        return "admitted"
    if re.search(r"abgewiesen|rejeté|respint", first, re.I):
        return "rejected"
    return "other"


def extract(d: dict) -> dict:
    """All deterministic evidence for one decisions row (dict)."""
    header = d.get("header") or ""
    full = d.get("full_text") or ""
    pb = party_block(header)
    m = _AGAINST.search(pb)
    appellant, respondent = (pb[: m.start()], pb[m.end():]) if m else (pb, "")
    area = area_of(d)
    out = outcome(d.get("dispositive") or "")
    panel = panel_size(header)
    single = bool(re.search(r"Einzelrichter|juge unique|giudice unico", header)) or panel == 1
    suva_party = bool(SUVA.search(pb))
    insurer_party = bool(INSURERS.search(pb)) and not suva_party
    beigeladen = bool(re.search(r"Beigeladen|mis(?:e)? en cause|chiamat[ao] in causa", pb, re.I)) and (
        suva_party or insurer_party or bool(UV_WORDS.search(pb)))
    f = {
        "area": area,
        "chamber": d.get("chamber") or "",
        "suva_party": suva_party,
        "suva_appellant": bool(SUVA.search(appellant)),
        "suva_mentioned": bool(SUVA.search(full)),
        "suva_mentions": len(SUVA.findall(full)),
        "insurer_party": insurer_party,
        "uv_co_party": beigeladen,
        "authority_appellant": bool(SUVA.search(appellant) or INSURERS.search(appellant) or re.search(
            r"IV-Stelle|Office (?:de l'assurance-invalidité|AI)|Ufficio AI|Ausgleichskasse|Caisse de compensation|"
            r"Arbeitslosenkasse|Caisse de chômage|Amt|Office|Departement|Département", appellant)),
        "uvg_n": len(UVG.findall(full)),
        "atsg_n": len(ATSG.findall(full)),
        "ivg_n": len(IVG.findall(full)),
        "vvg_n": len(VVG.findall(full)),
        "uv_words": len(UV_WORDS.findall(full)),
        "outcome": out,
        "nee": out == "nee",
        "moot": out == "moot",
        "single": single,
        "panel": panel,
        "five": panel >= 5,
        "starred": bool(d.get("starred")),
        "chars": int(d.get("chars") or len(full)),
        "lang": d.get("language") or "",
        "gegenstand": gegenstand(header),
    }
    # request to revise / interpret an earlier Federal Supreme Court judgement (chambers 8F, 9F, ...):
    # 247 in the train pool, none on Suva's lists
    f["revision"] = f["chamber"].endswith("F")
    f["substantive"] = not (f["nee"] or f["moot"] or f["single"] or f["revision"])
    f["uv_link"] = area in ("uv", "mv") or suva_party or f["uv_co_party"] or f["uvg_n"] >= 3 or f["suva_mentions"] >= 2
    # the case owner's explicit rule: Suva or another accident insurer (UVG/LAA) takes part in the proceedings
    f["uv_party"] = suva_party or f["uv_co_party"] or (insurer_party and area in ("uv", "mv"))
    return f


def is_candidate(f: dict) -> bool:
    """Worth an LLM reading: a judgement on the merits in accident / invalidity / private insurance,
    or any judgement with a concrete accident-insurance link.  (All 59 labelled positives qualify.)"""
    return f["substantive"] and (f["area"] in ("uv", "mv", "iv", "priv_ins") or f["uv_link"])


# Inputs of the scoring model.  Deliberately small: with ~60 labelled positives a wider vector (the full
# evidence vector below, or the LLM reading) fitted noise and did not rank better on the held-out quarter
# (see results/triage_eval.json).
MODEL_FEATURES = ("area_uv", "area_iv", "area_other_si", "area_priv_ins", "substantive_si", "uv_party",
                  "nee", "single", "moot", "starred", "five", "log_chars")


def model_vector(f: dict) -> dict[str, float]:
    v = vector(f)
    v["uv_party"] = float(f["uv_party"])
    return {k: v[k] for k in MODEL_FEATURES}


def vector(f: dict) -> dict[str, float]:
    """Full numeric evidence vector (chips, baselines); the model uses the MODEL_FEATURES subset."""
    a = f["area"]
    return {
        "area_uv": float(a in ("uv", "mv")),
        "area_iv": float(a == "iv"),
        "area_other_si": float(a in SOCIAL - {"uv", "mv", "iv"}),
        "area_priv_ins": float(a == "priv_ins"),
        "ch_8C": float(f["chamber"] == "8C"),
        "ch_9C": float(f["chamber"] == "9C"),
        "suva_party": float(f["suva_party"]),
        "suva_mentioned_only": float(f["suva_mentioned"] and not f["suva_party"]),
        "insurer_party_uv": float(f["insurer_party"] and a in ("uv", "mv")),
        "uv_co_party": float(f["uv_co_party"]),
        "authority_appellant": float(f["authority_appellant"]),
        "log_uvg": math.log1p(f["uvg_n"]),
        "log_atsg": math.log1p(f["atsg_n"]),
        "nee": float(f["nee"]),
        "moot": float(f["moot"]),
        "single": float(f["single"]),
        "five": float(f["five"]),
        "starred": float(f["starred"]),
        "admitted": float(f["outcome"] in ("admitted", "partial")),
        "log_chars": math.log(max(f["chars"], 1000) / 15000.0),
        "substantive_si": float(f["substantive"] and a in SOCIAL),
    }
