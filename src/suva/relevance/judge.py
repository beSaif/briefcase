"""Step 3: the grounded judge. The ruling against its 2 best-matching Suva picks (step 2), each with Suva's own
summary, the pick's matching consideration and the ruling's matching consideration.
Answers own_legal_point (yes | no) and verdict (new_aspect | departure | applied | different_issue) + reason.
Same inputs and prompt as analysis/relevance_pack/step3_judge.py.
"""
from __future__ import annotations

import re

from .. import llm
from .cards import compile_prompt, parse_last_json, prompt_lang
from .prompts_judge import JUDGE_PROMPTS, VERDICTS

REFS, PARA_CHARS, SUMMARY_CHARS = 2, 1500, 1500
ISSUE_CHARS = 1800
VERSION = "judge-v1"
ISSUE_RE = re.compile(
    r"(Streitig|Strittig|Umstritten|Unbestritten und streitig|Zu prüfen|Zu beurteilen|Streitgegenstand|Es stellt sich die Frage"
    r"|est litigieu|Le litige porte|Est seule litigieuse|Il s'agit de (?:déterminer|savoir|examiner)|La question (?:litigieuse|à trancher)|est de savoir si"
    r"|è controvers|[Oo]ggetto del contendere|Litigios[ao] è|Si tratta di (?:stabilire|esaminare)|Controvers[ao] è)",
    re.I)
HEAD = {
    "de": ("Referenz {n}: Urteil {case}, das die Suva in ihre Sammlung aufgenommen hat",
           "Zusammenfassung der Suva", "keine Zusammenfassung vorhanden",
           "Passende Erwägung im Referenzurteil ({label})", "Passende Erwägung im neuen Urteil ({label})",
           "Gemeinsam zitierte Artikel"),
    "fr": ("Référence {n} : arrêt {case}, retenu par la Suva dans son recueil",
           "Résumé de la Suva", "pas de résumé disponible",
           "Considérant correspondant de l'arrêt de référence ({label})", "Considérant correspondant du nouvel arrêt ({label})",
           "Articles cités en commun"),
}


def issue_text(d: dict) -> str:
    """The court's own statement of the dispute (fallback: the start of the considerations after E. 1)."""
    cons = d.get("considerations") or ""
    m = ISSUE_RE.search(cons)
    if m:
        start = cons.rfind("\n", 0, m.start()) + 1
        return cons[start:start + ISSUE_CHARS].strip()
    m2 = re.search(r"\n\s*2\.?\s*\n", cons)
    start = m2.end() if m2 else min(len(cons), 1500)
    return cons[start:start + ISSUE_CHARS].strip()


def references_block(refs: list[dict], lang: str, summaries: dict) -> str:
    h = HEAD[lang]
    blocks = []
    for n, ref in enumerate(refs[:REFS], start=1):
        s = summaries.get((ref["anchor"], lang)) or summaries.get((ref["anchor"], "fr" if lang == "de" else "de"))
        blocks.append("\n".join([
            f"### {h[0].format(n=n, case=ref['anchor'])}",
            f"{h[1]}: {s[:SUMMARY_CHARS] if s else h[2]}",
            f"{h[3].format(label=ref['anchor_passage']['label'])}:\n{ref['anchor_passage']['text'][:PARA_CHARS]}",
            f"{h[4].format(label=ref['query_passage']['label'])}:\n{ref['query_passage']['text'][:PARA_CHARS]}",
            f"{h[5]}: {', '.join(ref['shared_articles']) or '–'}"]))
    return "\n\n".join(blocks)


def judge(d: dict, refs: list[dict], summaries: dict, cache_only: bool = False) -> dict | None:
    """The judge's answer for one decisions row, or None if it cannot be parsed."""
    lang = prompt_lang(d.get("language"))
    messages = compile_prompt(JUDGE_PROMPTS[lang], fall=d["case_number"],
                              titel=f"{d.get('subject_area') or ''} · {d.get('title') or ''}",
                              streitfrage=issue_text(d), referenzen=references_block(refs, lang, summaries))
    out = parse_last_json(llm.chat(messages, max_tokens=1500, temperature=0.0, cache_only=cache_only))
    if not isinstance(out, dict):
        return None
    v = str(out.get("verdict") or "").strip().lower()
    out["verdict"] = v if v in VERDICTS else None
    lp = str(out.get("own_legal_point") or "").strip().lower()
    out["own_legal_point_bool"] = True if lp in ("yes", "ja", "oui", "true") else False if lp in ("no", "nein", "non", "false") else None
    out["parse_ok"] = out["verdict"] is not None and out["own_legal_point_bool"] is not None
    # a partly parsed answer is still used (verdict or own_legal_point), as in the analysis that fitted the model
    return out if out["verdict"] is not None or out["own_legal_point_bool"] is not None else None
