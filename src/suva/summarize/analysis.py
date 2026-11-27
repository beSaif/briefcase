"""Step 1 of the pipeline: a structured case note of the judgement (legal question, facts, the court's
principles and its application, each tied to a consideration number, outcome), written by Apertus in the
judgement's language, then checked deterministically against the judgement:

  * a consideration number that does not exist is re-anchored to the consideration whose text best
    matches the statement, or dropped;
  * a number that exists but whose text barely matches the statement, while another consideration
    clearly does, is re-anchored as well (both cases are reported in the note's `checks`).

Both language writers receive the same checked note, so the DE and FR versions share content and
references without one being a translation of the other.
"""
from __future__ import annotations

from .. import llm
from . import prompts
from . import source as S

ANALYSIS_MAX_TOKENS = 2000      # with a verbatim quote per point
WEAK = 0.2           # share of the statement's content words found in the cited consideration; below this
                     # the reference is treated as unsupported (dev: wrong refs scored 0.00-0.05, while a correct
                     # one scored 0.33 against a 0.67 restatement of the parties' positions, so only clear misses move)
MARGIN = 0.25        # and another consideration must be at least this much better


def _norm_ref(x) -> str:
    s = str(x or "").strip()
    s = s.replace("consid.", "").replace("E.", "").replace("Erw.", "").strip().rstrip(".")
    return s.split(" ")[0].split(",")[0] if s else ""


def notes_language(src: "S.Source") -> str:
    return src.language if src.language in ("de", "fr") else "de"


def analyse(src: "S.Source", model: str | None = None) -> dict:
    nl = notes_language(src)
    raw = llm.chat_json(prompts.analysis_prompt(src, nl), model=model, max_tokens=ANALYSIS_MAX_TOKENS)
    if not isinstance(raw, dict):
        raise llm.LLMError("analysis did not return a JSON object")
    k = (lambda de, fr: raw.get(de) if raw.get(de) is not None else raw.get(fr))
    notes = {
        "lang": nl,
        "question": str(k("rechtsfrage", "question") or "").strip(),
        "key_point": str(k("kernaussage", "point_cle") or "").strip(),
        "novelty": str(k("neuheit", "portee") or "").strip(),
        "facts": str(k("sachverhalt", "faits") or "").strip(),
        "principles": _items(k("grundsaetze", "principes")),
        "application": _items(k("anwendung", "application")),
        "outcome": str(k("ergebnis", "issue") or "").strip(),
        "form": str(k("form", "forme") or "").strip().lower(),
        "reasoning": str(k("begruendungsweg", "raisonnement") or "").strip(),
        "remarks": str(k("hinweise", "remarques") or "").strip(),
    }
    # the note is shown to the writers: statute abbreviations in the note's language (Italian judgements)
    from . import style
    for key in ("question", "key_point", "facts", "outcome", "reasoning", "remarks"):
        notes[key] = style.fix_law_abbreviations(notes[key], nl)[0]
    for it in notes["principles"] + notes["application"]:
        it["text"] = style.fix_law_abbreviations(it["text"], nl)[0]
    notes["checks"] = check_refs(notes, src)
    return notes


def _items(v) -> list[dict]:
    out = []
    for it in (v or [])[:5]:
        if isinstance(it, str):
            out.append({"text": it.strip(), "ref": "", "quote": ""})
        elif isinstance(it, dict):
            txt = str(it.get("text") or it.get("texte") or "").strip()
            ref = _norm_ref(it.get("erwaegung") or it.get("consid") or it.get("ref") or "")
            quote = str(it.get("zitat") or it.get("citation") or "").strip().strip("«»\"„“ ")
            if txt:
                out.append({"text": txt, "ref": ref, "quote": quote})
    return out


def _leaf(cid: str, ids) -> bool:
    return not any(x.startswith(cid + ".") for x in ids)


def _related(a: str, b: str) -> bool:
    return a == b or a.startswith(b + ".") or b.startswith(a + ".")


def check_refs(notes: dict, src: "S.Source") -> dict:
    """Verify / re-anchor the consideration numbers of the note in place; return a report for meta.

    First by the verbatim quote: where the quote is found (any language, also Italian), the deepest consideration
    containing it is the reference. A quote found nowhere in the judgement is dropped from the note (it would show
    the writers words the court never wrote). Without a usable quote, the lexical support check below decides."""
    rep = {"confirmed": [], "reanchored": [], "dropped": [], "unchecked": [], "quotes_found": 0, "quotes_missing": []}
    if not src.consid_ids:
        rep["unchecked"] = [i["ref"] for i in notes["principles"] + notes["application"] if i["ref"]]
        return rep
    sections = S.consideration_sections(src.considerations, src.consid_ids)
    same_lang = notes["lang"] == src.language
    for it in notes["principles"] + notes["application"]:
        ref = it["ref"]
        if it.get("quote"):
            at, score = S.locate_quote(it["quote"], sections)
            it["quote_found"] = at is not None
            if at is not None:
                rep["quotes_found"] += 1
                if _leaf(at, src.consid_ids) and S.lower_voice(sections.get(at, "")):
                    it["voice"] = "lower"           # the quote is the cantonal court's or a party's view
                    rep.setdefault("lower_voice", []).append(at)
                if (ref and ref != at and ref in src.consid_ids and _leaf(at, src.consid_ids)
                        and S.lower_voice(sections.get(at, "")) and not S.lower_voice(sections.get(ref, ""))):
                    # the model quoted the cantonal court's / a party's wording but cited the Federal Court's own
                    # consideration (8C_27/2026: 6.4 quoted from 6.1): keep its reference, drop the foreign quote
                    rep["confirmed"].append(ref)
                    rep.setdefault("lower_voice_quote_dropped", []).append(at)
                    it["quote"], it["quote_found"] = "", False
                    continue
                if ref == at or (ref in src.consid_ids and ref.startswith(at + ".")):
                    # (a quote spanning several sub-considerations is located in their parent: keep the model's
                    # more precise sub-consideration)
                    rep["confirmed"].append(ref)
                else:   # the quote is elsewhere (or the ref is a parent of where it is): the deepest section holding it
                    rep["reanchored"].append({"from": ref, "to": at, "by": "quote", "quote_score": round(score, 2)})
                    it["ref"] = at
                continue
            rep["quotes_missing"].append(it["quote"][:80])
            it["quote"] = ""
        if not ref:
            continue
        if not same_lang:   # e.g. Italian judgement, German note, no quote: only existence can be checked
            if ref in src.consid_ids:
                rep["unchecked"].append(ref)
            else:
                rep["dropped"].append(ref); it["ref"] = ""
            continue
        own, best, best_score = S.ref_support(it["text"], sections, ref)
        exists = ref in src.consid_ids
        if exists and _leaf(ref, src.consid_ids) and S.lower_voice(sections.get(ref, "")):
            it["voice"] = "lower"
        related = best and _related(best, ref)
        if exists and (own >= WEAK or related or best_score < own + MARGIN):
            rep["confirmed"].append(ref)
        elif best and best_score >= WEAK and not (_leaf(best, src.consid_ids) and S.lower_voice(sections.get(best, ""))):
            # (never onto a consideration that restates the cantonal court or a party: it shares the case's words
            # without being the Federal Court's reasoning, e.g. 8C_27/2026 6.4 -> 6.1)
            rep["reanchored"].append({"from": ref, "to": best, "by": "words", "support_from": round(own, 2),
                                      "support_to": round(best_score, 2)})
            it["ref"] = best
        elif exists:
            rep["confirmed"].append(ref)   # weak everywhere: keep the model's choice
        else:
            rep["dropped"].append(ref); it["ref"] = ""
    return rep


def refs(notes: dict | None) -> set[str]:
    if not notes:
        return set()
    return {i["ref"] for i in notes.get("principles", []) + notes.get("application", []) if i.get("ref")}
