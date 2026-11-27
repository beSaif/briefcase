"""Evidence chips and the 2-4 sentence DE/FR explanation shown to the lawyer.

Sentence 1 says what the case is about: the legal question as read by Apertus 70B
for candidates, otherwise chamber / legal area / subject from the bger.ch index.
Sentence 2 gives the deterministic reasons for or against relevance, including how
often Suva's legal service wrote up decisions of the same kind in the quarters the
model was fitted on.  For candidates, sentence 3 is Apertus' own reason for its decision
(decide.py) and the verdict names Apertus as the one who decided, with the statistical
estimate it read.  Otherwise the verdict comes from the score and the strongest
contributions of the estimate, so text and score always agree.
"""
from __future__ import annotations

import collections
import re

from ..summarize.style import fix_law_abbreviations
from . import features as F

# key -> (label_de, label_fr); {n} is filled with the value where it makes sense
CHIP = {
    "suva_party": ("Suva ist Partei", "La Suva est partie"),
    "suva_appellant": ("Beschwerde der Suva", "Recours de la Suva"),
    "suva_mentioned_only": ("Suva im Urteil erwähnt", "Suva mentionnée dans l'arrêt"),
    "insurer_party_uv": ("Privater Unfallversicherer ist Partei", "Assureur-accidents privé partie"),
    "uv_co_party": ("Unfallversicherer beigeladen", "Assureur-accidents appelé en cause"),
    "area_uv": ("Unfallversicherung (UVG)", "Assurance-accidents (LAA)"),
    "area_iv": ("Invalidenversicherung (IVG)", "Assurance-invalidité (LAI)"),
    "area_priv_ins": ("Privatversicherung / Haftpflicht", "Assurance privée / responsabilité civile"),
    "area_other_si": ("Andere Sozialversicherung", "Autre assurance sociale"),
    "substantive_si": ("Materielles Urteil (Sozialversicherung)", "Arrêt au fond (assurances sociales)"),
    "log_uvg": ("UVG/UVV {n}× zitiert", "LAA/OLAA citée {n}×"),
    "log_atsg": ("ATSG {n}× zitiert", "LPGA citée {n}×"),
    "log_chars": ("Ausführliche Begründung ({n} Zeichen)", "Motivation détaillée ({n} caractères)"),
    "short": ("Kurze Begründung ({n} Zeichen)", "Motivation brève ({n} caractères)"),
    "starred": ("Zur Publikation vorgesehen (BGE)", "Destiné à la publication (ATF)"),
    "five": ("Fünferbesetzung", "Composition à cinq juges"),
    "nee": ("Nichteintreten", "Irrecevabilité"),
    "moot": ("Als gegenstandslos abgeschrieben", "Rayé du rôle"),
    "single": ("Einzelrichterentscheid", "Décision du juge unique"),
    "revision": ("Revisionsgesuch (BGG)", "Demande de révision (LTF)"),
    "admitted": ("Beschwerde (teilweise) gutgeheissen", "Recours (partiellement) admis"),
    "authority_appellant": ("Beschwerde des Versicherers/der Behörde", "Recours de l'assureur/de l'autorité"),
    "llm_relevanz": ("Apertus-Lesart: Relevanz {n}/10", "Lecture Apertus: pertinence {n}/10"),
    "apertus_decision": ("Apertus-Entscheid: {n} %", "Décision Apertus: {n} %"),
    "llm_uv": ("Apertus-Lesart: UV-Bezug {n}/3", "Lecture Apertus: lien LAA {n}/3"),
    "override": ("Expertenentscheid", "Décision de l'expert"),
}

_ART = re.compile(r"\b[Aa]rt\.\s*(\d+[a-z]{0,6})(?:\s*(?:Abs\.|al\.|cpv\.)\s*\d+[a-z]*)?(?:\s*(?:lit\.|let\.|Bst\.)\s*[a-z])?"
                  r"(?:\s*(?:Ziff\.|ch\.|n\.)\s*\d+)?\s+(UVG|UVV|ATSG|IVG|IVV|LAA|OLAA|LPGA|LAI|RAI|VVG|LCA)\b")
_DE = {"LAA": "UVG", "OLAA": "UVV", "LPGA": "ATSG", "LAI": "IVG", "RAI": "IVV", "LCA": "VVG"}
_FR = {v: k for k, v in _DE.items()}


def top_articles(text: str, k: int = 2) -> list[tuple[str, str, int]]:
    """Most cited substantive provisions, e.g. [('Art. 6 UVG', 'art. 6 LAA', 7), ...]."""
    cnt = collections.Counter()
    for art, law in _ART.findall(text or ""):
        cnt[(art, _DE.get(law, law))] += 1
    out = []
    for (art, law), n in cnt.most_common(k):
        if n >= 2:
            out.append((f"Art. {art} {law}", f"art. {art} {_FR.get(law, law)}", n))
    return out


# ------------------------------------------------------------------ groups (for base rates in the text)
def group_of(f: dict) -> str:
    a = f["area"]
    if a in ("uv", "mv"):
        return "uv_merits" if f["substantive"] else "uv_procedural"
    if a == "iv":
        return "iv_merits" if f["substantive"] else "iv_procedural"
    if a in F.SOCIAL:
        return "other_si"
    if a == "priv_ins":
        return "priv_ins"
    return "other"


def _fmt_chars(n: int) -> str:
    return f"{n:,}".replace(",", "'")


def chips(f: dict, vec: dict, contrib: dict, a: dict | None, arts: list, override: dict | None,
          dec: dict | None = None) -> list[dict]:
    out = []

    def add(key, value=None, weight=None, n=None):
        de, fr = CHIP[key]
        if n is not None:
            de, fr = de.format(n=n), fr.format(n=n)
        out.append({"key": key, "label_de": de, "label_fr": fr,
                    "weight": None if weight is None else round(weight, 2), "value": value})

    if override:
        rel = bool(override.get("relevant"))
        de, fr = CHIP["override"]
        out.append({"key": "override", "label_de": f"{de}: {'relevant' if rel else 'nicht relevant'}",
                    "label_fr": f"{fr}: {'pertinent' if rel else 'non pertinent'}", "weight": None, "value": int(rel)})
    w_party = contrib.get("uv_party") if f["uv_party"] else None
    if f["suva_party"]:
        add("suva_party", True, w_party)
        w_party = None
        if f["suva_appellant"]:
            add("suva_appellant", True)
    elif f["suva_mentioned"]:
        add("suva_mentioned_only", f["suva_mentions"])
    if vec.get("insurer_party_uv"):
        add("insurer_party_uv", True, w_party)
        w_party = None
    if f["uv_co_party"]:
        add("uv_co_party", True, w_party)
    for key in ("area_uv", "area_iv", "area_priv_ins", "area_other_si"):
        if vec.get(key):
            add(key, True, contrib.get(key))
    if vec.get("substantive_si"):
        add("substantive_si", True, contrib.get("substantive_si"))
    elif f.get("revision"):
        add("revision", True, contrib.get("substantive_si"))
    for de, fr, n in arts:
        out.append({"key": "article", "label_de": de, "label_fr": fr, "weight": None, "value": n})
    if f["uvg_n"] >= 3:
        add("log_uvg", f["uvg_n"], n=f["uvg_n"])
    if f["atsg_n"] >= 3:
        add("log_atsg", f["atsg_n"], n=f["atsg_n"])
    related = f["area"] in F.SOCIAL or f["area"] == "priv_ins" or f["uv_link"]
    for key in ("starred", "five", "nee", "moot", "single"):
        if vec.get(key) and (related or key in ("starred", "nee", "moot", "single")):
            add(key, True, contrib.get(key))
    for key in ("admitted", "authority_appellant"):
        if vec.get(key) and related:
            add(key, True)
    w = contrib.get("log_chars") or 0.0
    if related and abs(w) >= 0.15:
        add("log_chars" if w > 0 else "short", f["chars"], w, n=_fmt_chars(f["chars"]))
    if not f["uv_link"] and f["area"] not in ("uv", "mv"):
        out.append({"key": "no_uv_link", "label_de": "Kein Bezug zur Unfallversicherung",
                    "label_fr": "Aucun lien avec l'assurance-accidents", "weight": None, "value": True})
    if dec:  # Apertus' decision sets the score; the older reading's 0-10 rating would only confuse next to it
        add("apertus_decision", dec["p"], n=dec["p"])
    elif a:
        add("llm_relevanz", a["relevanz"], n=a["relevanz"])
        add("llm_uv", a["uv_bezug"], n=a["uv_bezug"])
    return out


def band_of(score: float, thresholds: dict) -> str:
    return "high" if score >= thresholds["high"] else "medium" if score >= thresholds["medium"] else "low"


def _sentence(s: str) -> str:
    s = re.sub(r"\s+", " ", (s or "").strip())
    if s and not s[0].isupper() and s[0].isalpha():
        s = s[0].upper() + s[1:]
    return s if not s or s[-1] in ".!?…" else s + "."


_SPLIT = re.compile(r"(?<=[a-zäöüéèà\)»])[.;!?]\s+(?=[A-ZÄÖÜÉÈ«])")


def _first_sentence(s: str) -> str:
    """The LLM rationale sometimes runs to 2-3 sentences; the explanation keeps the first one."""
    return _sentence(_SPLIT.split(re.sub(r"\s+", " ", s or "").strip(), maxsplit=1)[0])


# neuter nouns Apertus sometimes gives a masculine article ('der von der Suva ermittelte Valideneinkommen')
_NEUTER = r"(?:Validen|Invaliden|Erwerbs|Ersatz|Vergleichs)?[Ee]inkommen|Taggeld|Gutachten|Urteil"


def _german_gender(t: str) -> str:
    """'der (von der Suva) ermittelte Valideneinkommen' -> 'das …': 'der' + adjective in -e + neuter noun is never
    correct German (a genitive / dative plural would need -en), so only that pattern is changed."""
    return re.sub(r"\b([Dd])er(\s+(?:von|vom)\s+(?:der|dem)\s+[\w-]+)?(\s+\w+e\s+)(" + _NEUTER + r")\b",
                  lambda m: m.group(1) + "as" + (m.group(2) or "") + m.group(3) + m.group(4), t)


def clean_llm_text(t: str, lang: str) -> str:
    """Apertus' reading goes into the explanation: statute abbreviations in the explanation's language (an Italian
    judgement gave 'Art. 26 OAI' in the German text; IVV / RAI is right) and the article of a few neuter nouns."""
    t, _ = fix_law_abbreviations(t, lang)
    if lang == "de":
        t = _german_gender(t)
    return t


def _context(d: dict, f: dict, lang: str) -> str:
    """Rule-based description of what the decision is (used when no LLM reading exists)."""
    ch = F.chamber_label(d.get("chamber"), lang)
    t = (d.get("title") or d.get("subject_area") or f.get("gegenstand") or "").strip().rstrip(",")
    area = F.area_label(f["area"], lang)
    if lang == "de":
        s = f"Urteil {d['case_number']} ({ch}" + (f", {area})" if f["area"] != "other" else ")")
        return s + (f" zu «{t}»." if t else ".")
    s = f"Arrêt {d['case_number']} ({ch}" + (f", {area})" if f["area"] != "other" else ")")
    return s + (f" concernant «{t}»." if t else ".")


def _fr_area(key: str) -> str:
    lab = F.area_label(key, "fr")
    return ("l'" if lab[0] in "aeiouAEIOU" else "la ") + lab


def _rate(rates: dict | None, g: str) -> tuple[int, int] | None:
    r = (rates or {}).get(g)
    return (r["pos"], r["n"]) if r and r.get("n") else None


def _reasons(f: dict, lang: str, rates: dict | None) -> str:
    """One sentence: the structural reasons for / against relevance."""
    de = lang == "de"
    g = group_of(f)
    r = _rate(rates, g)
    if f["moot"]:
        return ("Das Verfahren wurde als gegenstandslos abgeschrieben; es gibt keine Erwägungen zur Sache." if de else
                "La cause a été rayée du rôle; l'arrêt ne contient aucune considération sur le fond.")
    if f["nee"]:
        return ("Das Bundesgericht ist auf die Beschwerde nicht eingetreten, das Urteil enthält keine materiellen "
                "Erwägungen" + (" zur Unfallversicherung." if f["area"] in ("uv", "mv") else ".") if de else
                "Le Tribunal fédéral n'est pas entré en matière; l'arrêt ne contient aucune considération au fond"
                + (" en matière d'assurance-accidents." if f["area"] in ("uv", "mv") else "."))
    if f.get("revision"):
        return ("Revisions- oder Erläuterungsgesuch gegen ein früheres Urteil des Bundesgerichts: es geht nur um die "
                "engen Revisionsgründe des BGG, nicht um eine neue Rechtsfrage der Sozialversicherung." if de else
                "Demande de révision ou d'interprétation d'un arrêt antérieur du Tribunal fédéral: seuls les motifs "
                "de révision restreints de la LTF sont examinés, non une nouvelle question d'assurance sociale.")
    if f["single"]:
        return ("Einzelrichterlicher Entscheid über eine offensichtlich unzulässige oder unbegründete Beschwerde, ohne "
                "präjudizielle Bedeutung." if de else
                "Décision du juge unique sur un recours manifestement irrecevable ou infondé, sans portée de précédent.")
    if g == "uv_merits":
        who_de = ("Die Suva ist Partei" if f["suva_party"] else "Ein Unfallversicherer ist Partei" if f["uv_party"]
                  else "Das Urteil betrifft die Unfallversicherung")
        who_fr = ("La Suva est partie" if f["suva_party"] else "Un assureur-accidents est partie" if f["uv_party"]
                  else "L'arrêt concerne l'assurance-accidents")
        extra_de = " (zudem zur Publikation in der amtlichen Sammlung vorgesehen)" if f["starred"] else (
            " (zudem in Fünferbesetzung entschieden)" if f["five"] else "")
        extra_fr = " (de plus destiné à la publication au recueil officiel)" if f["starred"] else (
            " (de plus rendu à cinq juges)" if f["five"] else "")
        if de:
            s = f"{who_de}, und das Bundesgericht entscheidet materiell über eine Frage des UVG{extra_de}"
            return s + (f"; solche Urteile hat der Rechtsdienst in den Vergleichsquartalen in {r[0]} von {r[1]} Fällen "
                        f"zusammengefasst." if r else ".")
        s = f"{who_fr} et le Tribunal fédéral statue au fond sur une question de LAA{extra_fr}"
        return s + (f"; le service juridique a résumé {r[0]} de {r[1]} arrêts de ce type dans les trimestres de "
                    f"référence." if r else ".")
    if g == "iv_merits":
        if de:
            s = ("Materielles Urteil der Invalidenversicherung: Die Suva fasst solche Urteile nur zusammen, wenn die Aussage "
                 "auch für die Unfallversicherung gilt (etwa Einkommensvergleich, Beweiswert von Gutachten, Hilflosigkeit, "
                 "ATSG-Verfahren)")
            return s + (f"; in den Vergleichsquartalen {r[0]} von {r[1]}." if r else ".")
        s = ("Arrêt au fond de l'assurance-invalidité: la Suva ne résume de tels arrêts que si le principe vaut aussi pour "
             "l'assurance-accidents (comparaison des revenus, valeur probante des expertises, impotence, procédure LPGA)")
        return s + (f"; {r[0]} sur {r[1]} dans les trimestres de référence." if r else ".")
    if g == "other_si" and not f["uv_link"]:
        return (f"Es betrifft die {F.area_label(f['area'], 'de')} ohne Bezug zur Unfallversicherung: weder die Suva noch "
                f"ein anderer Unfallversicherer ist beteiligt." if de else
                f"Il concerne {_fr_area(f['area'])} sans lien avec l'assurance-accidents: ni la Suva ni un autre "
                f"assureur-accidents n'est impliqué.")
    if g == "priv_ins":
        return ("Privatversicherungs- oder Haftpflichtrecht: für die Suva nur ausnahmsweise relevant, etwa bei Regress oder "
                "Fragen, welche die Unfallversicherung berühren." if de else
                "Droit des assurances privées ou de la responsabilité civile: pertinent pour la Suva seulement "
                "exceptionnellement, par exemple en cas de recours ou de questions touchant l'assurance-accidents.")
    if f["uv_link"]:
        return ("Das Urteil berührt die Unfallversicherung nur am Rand (Erwähnung der Suva oder des UVG), ohne dass "
                "deren Rechtsfragen entschieden werden." if de else
                "L'arrêt ne touche l'assurance-accidents qu'en marge (mention de la Suva ou de la LAA) sans trancher "
                "de question qui la concerne.")
    if de:
        return ("Kein Bezug zur Unfallversicherung: weder die Suva noch ein anderer Unfallversicherer ist beteiligt, und das "
                "UVG wird nicht angewendet; Urteile dieses Rechtsgebiets hat der Rechtsdienst nie zusammengefasst.")
    return ("Aucun lien avec l'assurance-accidents: ni la Suva ni un autre assureur-accidents n'est impliqué et la LAA "
            "n'est pas appliquée; le service juridique n'a jamais résumé d'arrêt de ce domaine.")


def _score_txt(score: float) -> str:
    return "<1" if score < 1 else f"{score:.0f}"


def _verdict(score: float, band: str, top_pos: list[str], top_neg: list[str], lang: str) -> str:
    s = _score_txt(score)
    if lang == "de":
        head = {"high": f"Einstufung: hohe Relevanz (Score {s})", "medium": f"Einstufung: mittlere Relevanz (Score {s})",
                "low": f"Einstufung: geringe Relevanz (Score {s})"}[band]
        if band == "low":
            return f"{head}; dagegen spricht vor allem: {', '.join(top_neg)}." if top_neg else head + "."
        return f"{head}; ausschlaggebend: {', '.join(top_pos)}." if top_pos else head + "."
    head = {"high": f"Classement: pertinence élevée (score {s})", "medium": f"Classement: pertinence moyenne (score {s})",
            "low": f"Classement: pertinence faible (score {s})"}[band]
    if band == "low":
        return f"{head}; principalement en défaveur: {', '.join(top_neg)}." if top_neg else head + "."
    return f"{head}; déterminant: {', '.join(top_pos)}." if top_pos else head + "."


def _apertus_verdict(score: float, band: str, est: float | None, lang: str) -> str:
    s = _score_txt(score)
    e = "" if est is None else (f"; statistische Schätzung {_score_txt(est)} %" if lang == "de"
                                 else f"; estimation statistique {_score_txt(est)} %")
    if lang == "de":
        lvl = {"high": "hohe", "medium": "mittlere", "low": "geringe"}[band]
        return f"Entscheid von Apertus: {lvl} Relevanz (Score {s}{e})."
    lvl = {"high": "élevée", "medium": "moyenne", "low": "faible"}[band]
    return f"Décision d'Apertus: pertinence {lvl} (score {s}{e})."


def explanations(d: dict, f: dict, a: dict | None, chip_list: list[dict], score: float, band: str,
                 override: dict | None, rates: dict | None = None, dec: dict | None = None,
                 est: float | None = None) -> tuple[str, str]:
    weighted = [c for c in chip_list if c.get("weight") is not None]
    pos = sorted((c for c in weighted if c["weight"] > 0.2), key=lambda c: -c["weight"])[:3]
    neg = sorted((c for c in weighted if c["weight"] < -0.2), key=lambda c: c["weight"])[:2]
    # the LLM's rationale is shown only when it points the same way as the score
    llm_agrees = dec is None and a is not None and (
        (band == "high" and a["relevanz"] >= 6) or (band == "low" and a["relevanz"] <= 4)
        or (band == "medium" and 4 <= a["relevanz"] <= 7))
    out = []
    for lang in ("de", "fr"):
        parts = []
        if override:
            rel = bool(override.get("relevant"))
            note = (override.get("note") or "").strip()
            if lang == "de":
                parts.append(f"Von der Fachperson manuell als {'relevant' if rel else 'nicht relevant'} eingestuft"
                             + (f" («{note}»)." if note else "."))
            else:
                parts.append(f"Classé manuellement {'pertinent' if rel else 'non pertinent'} par le juriste"
                             + (f" («{note}»)." if note else "."))
        q = (a or {}).get("kernfrage_de" if lang == "de" else "kernfrage_fr") or ""
        if q:
            lead = f"{d['case_number']}: " if lang == "de" else f"{d['case_number']}: "
            parts.append(lead + _sentence(clean_llm_text(q, lang)))
        else:
            parts.append(_context(d, f, lang))
        parts.append(_reasons(f, lang, rates))
        why = (dec or {}).get("begruendung_de" if lang == "de" else "justification_fr") or ""
        if dec and why and not override:
            parts.append(_first_sentence(clean_llm_text(why, lang)))
        elif llm_agrees and not override:
            parts.append(_first_sentence(clean_llm_text(a["begruendung_de"] if lang == "de" else a["justification_fr"], lang)))
        labels = "label_de" if lang == "de" else "label_fr"
        if dec and not override:
            parts.append(_apertus_verdict(score, band, est, lang))
        else:
            parts.append(_verdict(score, band, [c[labels] for c in pos], [c[labels] for c in neg], lang))
        parts = [p for p in parts if p]
        if len(parts) > 4:  # keep 2-4 sentences: drop the LLM rationale first
            parts = parts[:2] + parts[-2:] if not override else parts[:3] + parts[-1:]
        out.append(" ".join(parts))
    return out[0], out[1]
