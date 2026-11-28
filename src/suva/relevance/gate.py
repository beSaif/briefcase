"""The relevance gate (H2) on a decisions row: which rulings can be relevant to Suva at all.

Social-insurance chambers 8C/9C, accident/military (UV/MV) or disability (IV) subject area, and a decision on the
merits (not inadmissible, not written off, not a single judge). It keeps all 59 rulings on Suva's Q4 2025 / Q1 2026
lists. Outcome and judge count use the same text rules as the analysis that fitted the model
(analysis/features.py), so the app reproduces the verified scores exactly.
"""
from __future__ import annotations

import re

UV = re.compile(r"Unfall|accidents?|infortuni|Militär|militaire|militare", re.I)
IV = re.compile(r"Invaliden|invalidité|invalidità", re.I)

INADM = re.compile(r"nicht eingetreten|n'entre pas en matière|irrecevable|inammissibile|non entra nel merito", re.I)
WRITTEN_OFF = re.compile(r"abgeschrieben|rayée du rôle|stralciat", re.I)
UPHELD = re.compile(r"gutgeheissen|admis|accolto", re.I)
DISMISSED = re.compile(r"abgewiesen|rejeté|respinto", re.I)
PARTLY = re.compile(r"teilweise gutgeheissen|partiellement admis|parzialmente accolto", re.I)
COMPOSITION = re.compile(r"(Besetzung|Composition|Composizione)(.*?)(Gerichtsschreiber|Greffi|Cancellier|Verfahrensbeteiligte|"
                         r"Participants|Parti)", re.S | re.I)
ROLE_WORDS = re.compile(r"(nebenamtliche[rn]? )?Bundesrichter(in|innen)?|Abteilungspräsident(in)?|Präsident(in)?|"
                        r"Juges? fédéra(l|ux|les?)|juges? suppléant(e)?s?|Présidente?|Mmes?|MM\.|M\.|\bles\b|\bla\b|\ble\b|"
                        r"giudic[ei] federal[ei]|Presidente|Giudic[ei]|Juge")


def outcome(dispositive: str) -> str:
    head = (dispositive or "")[:600]
    decided = UPHELD.search(head) or DISMISSED.search(head)
    if INADM.search(head) and not decided:
        return "inadmissible"
    if WRITTEN_OFF.search(head) and not decided:
        return "written_off"
    if PARTLY.search(head):
        return "partly_upheld"
    if UPHELD.search(head):
        return "upheld"
    if DISMISSED.search(head):
        return "dismissed"
    return "other"


def judge_count(header: str) -> int | None:
    m = COMPOSITION.search(header or "")
    if not m:
        return None
    names = [n.strip(" .\n") for n in re.split(r",|\bund\b|\bet\b|\be\b", ROLE_WORDS.sub("", m.group(2)))]
    return sum(1 for n in names if re.match(r"[A-ZÄÖÜÉ][\wäöüéèà'\- ]+$", n))


def area(d: dict) -> str | None:
    sa = d.get("subject_area") or ""
    return "UV/MV" if UV.search(sa) else "IV" if IV.search(sa) else None


def check(d: dict) -> dict | None:
    """Gate facts for one decisions row, or None if the ruling does not pass the gate."""
    if (d.get("chamber") or "") not in ("8C", "9C"):
        return None
    a = area(d)
    if a is None:
        return None
    out = outcome(d.get("dispositive") or "")
    judges = judge_count(d.get("header") or "")
    if out in ("inadmissible", "written_off") or (judges if judges is not None else 3) <= 1:
        return None
    return {"area": a, "outcome": out, "judges": judges}


def why_outside(d: dict) -> tuple[str, str]:
    """(German, French) reason a ruling does not pass the gate (call only when check(d) is None)."""
    ch = d.get("chamber") or "?"
    if ch not in ("8C", "9C"):
        return (f"Abteilung {ch}, keine sozialversicherungsrechtliche Abteilung (8C/9C)",
                f"cour {ch}, pas une cour de droit social (8C/9C)")
    if area(d) is None:
        sa = d.get("subject_area") or "–"
        return (f"Sachgebiet «{sa}», weder Unfall- noch Invalidenversicherung",
                f"domaine « {sa} », ni assurance-accidents ni assurance-invalidité")
    out = outcome(d.get("dispositive") or "")
    if out == "inadmissible":
        return ("Nichteintreten, keine Entscheidung in der Sache", "irrecevable, pas de décision sur le fond")
    if out == "written_off":
        return ("abgeschrieben, keine Entscheidung in der Sache", "rayé du rôle, pas de décision sur le fond")
    return ("Einzelrichterentscheid, keine Entscheidung in der Sache", "décision d'un juge unique, pas de décision sur le fond")


def quarter(decision_date: str | None) -> str | None:
    if not decision_date:
        return None
    return f"{decision_date[:4]} Q{(int(decision_date[5:7]) - 1) // 3 + 1}"
