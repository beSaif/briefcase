"""Why a ruling got its relevance score, in German and French: the reason text and the evidence chips.

Chips carry the factor's real contribution to the score (logit units, as in the "How we got this score" popup):
positive = raised it, negative = lowered it. Card and judge texts are quoted in the ruling's language.
"""
from __future__ import annotations

import re

from ..summarize.style import fix_law_abbreviations

_NEUTER = r"(?:Validen|Invaliden|Erwerbs|Ersatz|Vergleichs)?[Ee]inkommen|Taggeld|Gutachten|Urteil"


def _german_gender(t: str) -> str:
    """'der (von der Suva) ermittelte Valideneinkommen' -> 'das …': 'der' + adjective in -e + neuter noun is never
    correct German (a genitive / dative plural would need -en), so only that pattern is changed."""
    return re.sub(r"\b([Dd])er(\s+(?:von|vom)\s+(?:der|dem)\s+[\w-]+)?(\s+\w+e\s+)(" + _NEUTER + r")\b",
                  lambda m: m.group(1) + "as" + (m.group(2) or "") + m.group(3) + m.group(4), t)


def clean_llm_text(t: str, lang: str) -> str:
    """Apertus text in an explanation: statute abbreviations in the explanation's language (an Italian judgement gave
    'Art. 26 OAI' in a German text; IVV / RAI is right) and the article of a few neuter nouns."""
    t, _ = fix_law_abbreviations(t, lang)
    if lang == "de":
        t = _german_gender(t)
    return t


# feature key -> (German, French) label of the chip / popup factor
LABELS = {
    "is_uv": ("Unfall- oder Militärversicherung", "Assurance-accidents ou militaire"),
    "iv_not_dismissed": ("IV-Urteil, nicht abgewiesen", "Arrêt AI, recours pas rejeté"),
    "card_rule_work": ("Gericht legt eine Regel aus oder präzisiert sie", "Le Tribunal interprète ou précise une règle"),
    "card_fact_only": ("Gericht wendet nur gefestigte Regeln auf den Sachverhalt an", "Le Tribunal applique seulement la jurisprudence aux faits"),
    "card_full_review": ("Volle Rechtskontrolle", "Plein examen en droit"),
    "card_insured_wins": ("Versicherte Person obsiegt (ganz oder teilweise)", "La personne assurée obtient gain de cause (en tout ou partie)"),
    "own_legal_point": ("Eigener Rechtssatz über den Fall hinaus", "Règle de droit propre au-delà du cas"),
    "v_new_aspect": ("Neuer Aspekt ggü. Suva-Urteilen", "Aspect nouveau par rapport à la Suva"),
    "v_departure": ("Weicht von Suva-Urteilen ab", "S'écarte des arrêts de la Suva"),
    "v_applied": ("Wendet dieselbe Regel an wie Suva-Urteile", "Applique la même règle que les arrêts de la Suva"),
    "v_different_issue": ("Andere Rechtsfrage als Suva-Urteile", "Autre question que les arrêts de la Suva"),
}
COURT_ACTION = {
    "interpret": ("legt das Gericht eine Bestimmung aus", "le Tribunal interprète une disposition"),
    "refine": ("präzisiert das Gericht eine Regel", "le Tribunal précise une règle"),
    "extend": ("überträgt das Gericht eine Regel auf einen neuen Fall", "le Tribunal applique une règle à un cas nouveau"),
    "confirm_disputed": ("bestätigt das Gericht eine bestrittene Regel", "le Tribunal confirme une règle contestée"),
    "apply_to_facts": ("wendet das Gericht gefestigte Regeln auf den Sachverhalt an", "le Tribunal applique une jurisprudence établie aux faits"),
    "arbitrariness_only": ("prüft das Gericht nur auf Willkür", "le Tribunal n'examine que l'arbitraire"),
    "depart": ("ändert das Gericht seine Praxis", "le Tribunal modifie sa pratique"),
    "procedural": ("entscheidet das Gericht nur eine Verfahrensfrage", "le Tribunal tranche une question de procédure"),
}
REVIEW = {"full": ("mit voller Rechtskontrolle", "avec plein examen en droit"),
          "arbitrariness": ("unter Willkürprüfung", "sous l'angle de l'arbitraire"),
          "mixed": ("mit teils eingeschränkter Prüfung", "avec un examen en partie restreint")}
VERDICT = {"new_aspect": ("bringt einen neuen Aspekt", "apporte un aspect nouveau"),
           "departure": ("weicht davon ab", "s'en écarte"),
           "applied": ("wendet dieselbe Regel nur an", "applique seulement la même règle"),
           "different_issue": ("betrifft eine andere Rechtsfrage", "traite une autre question de droit")}
AREA = {"UV/MV": ("Unfall-/Militärversicherung", "assurance-accidents / militaire"), "IV": ("Invalidenversicherung", "assurance-invalidité")}
OUTCOME = {"dismissed": ("abgewiesen", "rejeté"), "upheld": ("gutgeheissen", "admis"),
           "partly_upheld": ("teilweise gutgeheissen", "partiellement admis"), "other": ("anderer Ausgang", "autre issue")}
BAND = {"high": ("hohe Relevanz", "pertinence élevée"), "medium": ("mittlere Relevanz", "pertinence moyenne"),
        "low": ("geringe Relevanz", "pertinence faible")}
LANG = {"de": 0, "fr": 1}


def score_txt(score: float) -> str:
    return "<1" if score < 1 else str(round(score))


def chips(x: dict, contrib: dict, card: dict | None, judge: dict | None, evidence: list | None, override: dict | None) -> list[dict]:
    """Evidence chips: every factor that is present or moved the score noticeably, strongest first."""
    out = []
    for k, (de, fr) in LABELS.items():
        w = contrib.get(k, 0.0)
        if x.get(k) or abs(w) >= 0.15:
            label_de, label_fr = (de, fr) if x.get(k) else (f"Nicht: {de}", f"Pas : {fr}")
            out.append({"key": k, "label_de": label_de, "label_fr": label_fr, "weight": round(w, 2), "value": bool(x.get(k))})
    out.sort(key=lambda c: -abs(c["weight"]))
    if evidence:
        top = evidence[0]
        out.append({"key": "closest_pick", "label_de": f"Nächstes Suva-Urteil: {top['anchor']}",
                    "label_fr": f"Arrêt Suva le plus proche : {top['anchor']}", "weight": None, "value": True})
    if override:
        rel = bool(override.get("relevant"))
        out.insert(0, {"key": "override", "label_de": "Ihr Entscheid: relevant" if rel else "Ihr Entscheid: nicht relevant",
                       "label_fr": "Votre décision : pertinent" if rel else "Votre décision : pas pertinent", "weight": None, "value": rel})
    return out


def explanation(d: dict, g: dict, card: dict | None, judge: dict | None, evidence: list | None, score: float, band: str,
                lang: str, held_out: str | None) -> str:
    """A ruling inside the gate: area and outcome, how the court reasoned, how it compares with Suva's picks, verdict."""
    i = LANG[lang]
    c, j = card or {}, judge or {}
    parts = [f"{AREA[g['area']][i]}, " + ("in der Sache entschieden" if lang == "de" else "jugé sur le fond")
             + f" ({OUTCOME.get(g['outcome'], OUTCOME['other'])[i]})."]
    ca, rv = COURT_ACTION.get(c.get("court_action") or ""), REVIEW.get(c.get("standard_of_review") or "")
    if ca:
        lead = "Laut Karteikarte " if lang == "de" else "Selon la fiche, "
        parts.append(lead + ca[i] + (f", {rv[i]}" if rv else "") + ".")
    if evidence and j.get("verdict") in VERDICT:
        pick = evidence[0]["anchor"]
        parts.append((f"Im Vergleich mit den von der Suva aufgenommenen Urteilen (nächstes: {pick}) " if lang == "de"
                      else f"Par rapport aux arrêts retenus par la Suva (le plus proche : {pick}), l'arrêt ") + VERDICT[j["verdict"]][i] + ".")
    q = c.get("legal_question")
    if q:
        parts.append(("Rechtsfrage: «" if lang == "de" else "Question de droit : « ") + clean_llm_text(str(q).strip().rstrip("."), lang)
                     + ("»." if lang == "de" else " »."))
    parts.append(("Einstufung: " if lang == "de" else "Classement : ") + f"{BAND[band][i]} (Score {score_txt(score)})."
                 + (f" {held_out}" if held_out else ""))
    return " ".join(parts)


def outside_explanation(d: dict, reason: tuple[str, str], lang: str) -> str:
    i = LANG[lang]
    head = (f"Urteil {d['case_number']} ({d.get('subject_area') or '–'})." if lang == "de"
            else f"Arrêt {d['case_number']} ({d.get('subject_area') or '–'}).")
    gate = ("Ausserhalb des Relevanz-Filters: " if lang == "de" else "Hors du filtre de pertinence : ") + reason[i] + "."
    tail = ("Die Suva hat solche Urteile nie in ihre Sammlung aufgenommen. Einstufung: geringe Relevanz." if lang == "de"
            else "La Suva n'a jamais retenu de tels arrêts dans son recueil. Classement : pertinence faible.")
    return " ".join([head, gate, tail])
