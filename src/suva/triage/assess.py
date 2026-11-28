"""Apertus 70B reading of one candidate judgement -> small structured verdict.

Only decisions the deterministic stage marks as candidates (substantive social-
insurance judgements, or anything mentioning Suva / UVG / accident insurance)
are sent here; the others get a rule-based explanation.  The reading supplies the
legal question (DE/FR) and a one-line rationale for the lawyer-facing explanation
and two evidence chips.  It does not change the score: on the cross-quarter
evaluation neither this rubric nor stronger ones (incl. the -thinking variant)
ranked better than the structural model (results/triage_eval.json).

Leakage note: the prompt contains no labelled Q4 2025 / Q1 2026 material.  The
illustrative key statements below come from Suva's Q3 2025 example summaries
(decided July-September 2025), which lie outside both evaluation quarters.
"""
from __future__ import annotations

import re

from .. import config, llm

MODEL = config.LLM_NAME  # apertus-v1-5-70b
PROMPT_VERSION = "triage-v2"

SYSTEM = """Du bist Juristin im Rechtsdienst der Suva (Schweizerische Unfallversicherungsanstalt). Du sichtest neue Urteile des Bundesgerichts und entscheidest, ob ein Urteil für die Suva so wichtig ist, dass es intern zusammengefasst wird (rund 30 von 2000 Urteilen pro Quartal).

Typisch relevant:
- Materielle Urteile zur obligatorischen Unfallversicherung (UVG/LAA), mit der Suva oder einem privaten Unfallversicherer als Partei: Unfallbegriff, unfallähnliche Körperschädigung, natürlicher und adäquater Kausalzusammenhang (Schleudertrauma, psychische Leiden), Status quo ante, Berufskrankheit, Heilbehandlung, Taggeld und versicherter Verdienst, Invalidenrente und Einkommensvergleich (LSE-Tabellenlöhne), Integritätsentschädigung, Hilflosenentschädigung, Pflegeleistungen, Rückfall und Spätfolgen, Revision, Rückforderung, Prämien, Versicherungsunterstellung, Einspracheverfahren.
- Urteile anderer Sozialversicherungen (vor allem Invalidenversicherung) mit verallgemeinerbaren Aussagen, die auch für die Unfallversicherung gelten: Beweiswert von Gutachten, Einkommensvergleich, Verwertbarkeit der Restarbeitsfähigkeit, Hilflosigkeit, Revision, Verfahren nach ATSG (rechtliches Gehör, Rechtsverzögerung, Fristen, Kosten).
- Selten: Privatversicherungs- oder Haftpflichturteile zu Fragen, welche die Unfallversicherung berühren (Schadenminderungspflicht, Regress).
Weniger relevant: blosse Beweiswürdigung im Einzelfall ohne neue Aussage, Nichteintreten, reine Kostenfragen. Ohne Bezug zur Sozial- oder Unfallversicherung (Straf-, Familien-, Ausländer-, Steuer-, Baurecht usw.) nie relevant.

Beispiele für Kernaussagen, welche die Suva-Juristen zusammengefasst haben:
- Ein Suizid ist nur dann ein versicherter Unfall, wenn er im Zustand der Urteilsunfähigkeit begangen wurde.
- Eine akute Vergiftung mit Toluol war keine Berufskrankheit.
- Bei einem weiteren versicherten Unfall ist der Invaliditätsgrad gesamthaft nach den Regeln der Rentenrevision festzusetzen.
- Der Einspracheentscheid muss alle bis zu seinem Erlass eingetretenen Tatsachen berücksichtigen.
- Für das Valideneinkommen ist auch das Einkommen aus einer Nebenbeschäftigung zu berücksichtigen.
- Ausbildungen ohne praktische Erfahrung begründen nicht das LSE-Kompetenzniveau 2.
- Es ist Sache der Gutachterin, die Modalitäten der Begutachtung (z.B. Dolmetscher) zu bestimmen (IV-Fall).
- Die Sozialhilfebehörde ist legitimiert, eine ablehnende IV-Verfügung in eigenem Namen anzufechten (IV-Fall).
- Der Versicherer muss einen verlangten Berufswechsel ankündigen und eine Übergangsfrist von drei bis fünf Monaten einräumen (Krankentaggeld nach VVG).

Antworte ausschliesslich mit einem kurzen JSON-Objekt. Jedes Textfeld höchstens 30 Wörter, ein einziger Satz.
{"uv_bezug": <0 kein Bezug zur Unfallversicherung | 1 entfernt | 2 auf die Unfallversicherung übertragbar | 3 direkt UVG oder Suva>,
 "grundsatz": <0 reiner Einzelfall/Beweiswürdigung | 1 bestätigt bekannte Praxis | 2 präzisiert die Praxis | 3 neue Leitlinie oder Praxisänderung>,
 "relevanz": <0-10: 9-10 nur Leitentscheid oder Praxisänderung zum UVG; 6-8 materielles UVG-Urteil mit verallgemeinerbarer Aussage; 4-5 UVG-Einzelfall ohne neue Aussage oder übertragbares IV/ATSG-Urteil; 1-3 entfernter Bezug; 0 kein Bezug>,
 "kernfrage_de": "<welche Rechtsfrage das Bundesgericht entscheidet und wie, konkret>",
 "kernfrage_fr": "<la même chose en français juridique>",
 "begruendung_de": "<warum für die Suva relevant oder nicht>",
 "justification_fr": "<pourquoi pertinent ou non pour la Suva>"}"""


def _clip(s: str | None, n: int) -> str:
    s = re.sub(r"[ \t]+", " ", s or "").strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + " […]"


def judgement_excerpt(d: dict) -> str:
    """~11k characters: parties + subject, start of the facts, the core of the reasoning, the ruling."""
    header = d.get("header") or ""
    m = re.search(r"Verfahrensbeteiligte|Participants à la procédure|Parties|Parti\b", header)
    head = header[m.start():] if m else header
    cons = d.get("considerations") or ""
    if len(cons) > 7500:
        cons = cons[:5800] + "\n[…]\n" + cons[-1700:]
    return (f"Urteil {d.get('case_number')} vom {d.get('decision_date')} ({d.get('chamber')}; "
            f"Rechtsgebiet: {d.get('subject_area') or '-'}; Titel: {d.get('title') or '-'})\n\n"
            f"{_clip(head, 1200)}\n\nSACHVERHALT\n{_clip(d.get('facts'), 2500)}\n\n"
            f"ERWÄGUNGEN\n{cons}\n\nDISPOSITIV\n{_clip(d.get('dispositive'), 600)}")


def _int(x, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(round(float(x)))))
    except (TypeError, ValueError):
        return lo


def assess(d: dict) -> dict:
    """LLM verdict for one decision row. Cached by llm.chat, so re-runs are free."""
    obj = llm.chat_json(
        [{"role": "system", "content": SYSTEM},
         {"role": "user", "content": judgement_excerpt(d)}],
        model=MODEL, max_tokens=700, temperature=0.0)
    if not isinstance(obj, dict):
        raise ValueError(f"expected a JSON object, got {type(obj).__name__}")
    return {
        "kernfrage_de": str(obj.get("kernfrage_de") or "").strip(),
        "kernfrage_fr": str(obj.get("kernfrage_fr") or "").strip(),
        "uv_bezug": _int(obj.get("uv_bezug"), 0, 3),
        "grundsatz": _int(obj.get("grundsatz"), 0, 3),
        "relevanz": _int(obj.get("relevanz"), 0, 10),
        "begruendung_de": str(obj.get("begruendung_de") or "").strip(),
        "justification_fr": str(obj.get("justification_fr") or "").strip(),
        "model": MODEL,
    }
