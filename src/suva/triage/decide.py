"""Apertus makes the relevance call.

For every candidate (see features.is_candidate) Apertus 70B reads the judgement together with
  * the deterministic facts (legal area, parties, outcome, panel, BGE flag, length),
  * how often Suva's legal service wrote up rulings of the same group in the labelled quarters, and
  * the estimate of the small statistical model (a probability, labelled as a hint, not a verdict),
and returns its own decision: relevant or not, a probability 0-100 and a one-sentence reason in DE and FR.
That probability is the relevance score; the statistical estimate only breaks ties between equal answers.
Decisions that are not candidates (no social-/accident-insurance ruling on the merits) are never read and
stay "not relevant": the rules act as the retrieval step, Apertus as the classifier.

Leakage: the hint and the base rates for a labelled quarter come from a model fitted on the *other* quarter
only; the prompt contains no decision from either labelled quarter.
"""
from __future__ import annotations

from .. import config, llm
from . import assess, explain, features as F

MODEL = config.LLM_NAME
PROMPT_VERSION = "decide-v1"

GROUP_DE = {
    "uv_merits": "materielle Urteile zur Unfall- oder Militärversicherung",
    "uv_procedural": "Nichteintretens-, Abschreibungs- oder Einzelrichterentscheide zur Unfallversicherung",
    "iv_merits": "materielle Urteile zur Invalidenversicherung",
    "iv_procedural": "Nichteintretens-, Abschreibungs- oder Einzelrichterentscheide zur Invalidenversicherung",
    "other_si": "Urteile anderer Sozialversicherungen (AHV, BVG, KV, ALV, EL usw.)",
    "priv_ins": "Privatversicherungs- und Haftpflichturteile",
    "other": "Urteile anderer Rechtsgebiete",
}
OUTCOME_DE = {"nee": "Nichteintreten", "moot": "abgeschrieben/gegenstandslos", "partial": "teilweise gutgeheissen",
              "admitted": "gutgeheissen", "rejected": "abgewiesen", "other": "unklar"}

# The Suva criteria are the same as in the reading prompt (assess.SYSTEM, up to its key statements).
_CRITERIA = assess.SYSTEM.split("Antworte ausschliesslich")[0].strip()

SYSTEM = _CRITERIA + """

DEINE AUFGABE: Du triffst den Entscheid, ob die Suva dieses Urteil zusammenfasst. Lies das Urteil selbst.
Du erhältst zusätzlich Strukturmerkmale, die Quote, mit der die Suva Urteile derselben Gruppe in früheren Quartalen zusammengefasst hat, und die Schätzung eines kleinen statistischen Modells, das nur diese Strukturmerkmale kennt (nicht den Inhalt). Die Schätzung ist ein Hinweis, kein Entscheid: Weiche davon ab, wenn der Inhalt des Urteils dafür spricht (z.B. eine verallgemeinerbare Aussage zum UVG oder zum Gutachten- und Einkommensvergleichsrecht spricht für die Aufnahme; reine Beweiswürdigung im Einzelfall, ein reiner Kosten- oder Fristpunkt oder fehlender Bezug zur Unfallversicherung dagegen). Die Suva verpasst ungern ein relevantes Urteil: Im Zweifel eher aufnehmen.

Antworte ausschliesslich mit einem kurzen JSON-Objekt:
{"entscheid": "relevant" | "nicht relevant",
 "wahrscheinlichkeit": <0-100, deine Wahrscheinlichkeit, dass die Suva dieses Urteil zusammenfasst>,
 "begruendung_de": "<ein Satz, höchstens 30 Wörter: der ausschlaggebende Grund>",
 "justification_fr": "<la même chose en français, une phrase>"}"""


def facts_text(f: dict, rates: dict | None, prior: float | None) -> str:
    """The structural facts, base rate and statistical hint, as German text for the prompt."""
    party = []
    if f["suva_party"]:
        party.append("Suva ist Partei" + (" (Beschwerdeführerin)" if f["suva_appellant"] else ""))
    elif f["suva_mentioned"]:
        party.append(f"Suva wird {f['suva_mentions']}× erwähnt, ist aber nicht Partei")
    if f["insurer_party"]:
        party.append("ein privater Versicherer ist Partei")
    if f["uv_co_party"]:
        party.append("ein Unfallversicherer ist beigeladen")
    lines = [
        f"- Rechtsgebiet: {F.area_label(f['area'], 'de')}; Abteilung: {F.chamber_label(f['chamber'], 'de')}",
        f"- Ergebnis: {OUTCOME_DE.get(f['outcome'], f['outcome'])}"
        + ("; Einzelrichterentscheid" if f["single"] else "")
        + ("; Fünferbesetzung" if f["five"] else "")
        + ("; zur Publikation in der amtlichen Sammlung (BGE) vorgesehen" if f["starred"] else ""),
        f"- Parteien: {'; '.join(party) if party else 'weder Suva noch ein Unfallversicherer beteiligt'}",
        f"- Länge der Begründung: {f['chars']:,} Zeichen; UVG/UVV {f['uvg_n']}×, ATSG {f['atsg_n']}× zitiert".replace(",", "'"),
    ]
    g = explain.group_of(f)
    r = (rates or {}).get(g)
    if r and r.get("n"):
        lines.append(f"- Gruppe: {GROUP_DE[g]}. In den Vergleichsquartalen hat die Suva {r['pos']} von {r['n']} "
                     f"solchen Urteilen zusammengefasst ({100 * r['pos'] / r['n']:.0f} %).")
    if prior is not None:
        lines.append(f"- Schätzung des statistischen Modells (nur Strukturmerkmale): {100 * prior:.0f} %")
    return "\n".join(lines)


def _int(x, lo: int, hi: int) -> int | None:
    try:
        return max(lo, min(hi, int(round(float(x)))))
    except (TypeError, ValueError):
        return None


def decide(d: dict, f: dict, rates: dict | None, prior: float | None, cache_only: bool = False) -> dict:
    """Apertus's decision for one decisions row (full row dict). Cached by llm.chat; cache_only never calls the
    endpoint (raises if the decision was not made before)."""
    user = ("STRUKTURMERKMALE\n" + facts_text(f, rates, prior) + "\n\nURTEIL\n" + assess.judgement_excerpt(d))
    obj = llm.chat_json([{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                        model=MODEL, max_tokens=400, temperature=0.0, cache_only=cache_only)
    if not isinstance(obj, dict):
        raise ValueError(f"expected a JSON object, got {type(obj).__name__}")
    rel = str(obj.get("entscheid") or "").strip().lower()
    relevant = rel.startswith("relevant") or rel in ("ja", "yes", "true")
    p = _int(obj.get("wahrscheinlichkeit"), 0, 100)
    if p is None:
        p = 70 if relevant else 20
    return {"relevant": relevant, "p": p, "begruendung_de": str(obj.get("begruendung_de") or "").strip(),
            "justification_fr": str(obj.get("justification_fr") or "").strip(), "model": MODEL,
            "prompt_version": PROMPT_VERSION}
