"""Summarisation pipeline: judgement -> Eckdaten (deterministic) -> case note (Apertus, consideration refs
checked against the text) -> DE and FR writers in parallel (few-shots, terminology) -> fix-ups ->
verification -> (repair) -> store.

    suva summarize --ids 8C_256/2025 04-05-2026-8C_256-2025 [--force]
    suva summarize --pool q2-2026-decided --top 10      # N highest triage scores; resumable, concurrent
    suva summarize --eval --set dev|test [--judge] [--baseline] --tag NAME   (leave-one-out, see evaluate.py)
    suva summarize --eval --report final-plan-test --compare ...            (results/summary_eval*.{json,md})
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from .. import config, llm, store
from . import analysis, fewshot, grounding, lessons, prompts, review
from . import source as S
from ..messages import Step
from . import style, verify

PIPELINE_VERSION = "sum-v4"   # v4: facts without dates or procedure, narrative or headnote shape, length by judgement size
# Apertus self-check of the draft against the judgement (review.py). Off by default: on the top-ranked Q2 2026
# cases it reported no error at all for drafts with clear factual errors and backed "ok" verdicts with invented
# quotes (see review.py), at +10-45 s per call. SUVA_SUM_REVIEW=1 switches it on.
REVIEW = os.environ.get("SUVA_SUM_REVIEW", "0") == "1"
# Sentence grounding (grounding.py): Apertus names the supporting passage per sentence, code verifies it. Off by
# default: on the audited Q2 2026 top 30 (docs/audit/grounding_eval.json) it flagged 6 of 18 labelled errors but
# 33 % of all sentences, 37 of 42 flags in the audited top 10 on sentences audited as correct, median +43 s.
# The deterministic figures part runs always (verify.check). SUVA_SUM_GROUNDING=1 adds the Apertus part as warnings.
GROUNDING = os.environ.get("SUVA_SUM_GROUNDING", "0") == "1"
WRITER_MAX_TOKENS = 1600
DEFAULT_MODE = "plan"        # see evaluate.py / results/summary_eval.json for the mode comparison
K_SHOTS = 4


def _model() -> str:
    return config.LLM_NAME


def _degenerate(text: str) -> bool:
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 30]
    return len(sents) > 4 and len(set(sents)) < 0.7 * len(sents)


def _clean_reply(text: str) -> str:
    t = text.strip()
    t = re.sub(r"^(Zusammenfassung|Résumé|Resume|Summary)\s*:?\s*\n", "", t, flags=re.I)
    t = re.sub(r"^(BGer-Urteil|Arrêt du TF)[^\n]{0,80}\n", "", t)     # a title line despite instructions
    t = t.strip().strip("<>").strip()
    return t


def _locate(text: str, a: str) -> str | None:
    """`a` as it occurs in `text`: exactly, up to whitespace, or, for a span of whole sentences that the model
    copied back with a small slip ('Helsana a octroyé' for 'Helsana a alors octroyé'), the run of sentences of
    `text` with a similarity of at least 0.9."""
    if a in text:
        return a
    m = re.search(re.escape(re.sub(r"\s+", " ", a.strip())).replace(r"\ ", r"\s+"), text)
    if m:
        return m.group(0)
    if len(a.split()) < 8:
        return None
    words = list(re.finditer(r"\S+", text))
    n = len(a.split())
    best, best_r = None, 0.0
    for i in range(len(words)):
        for L in range(max(1, n - 3), n + 4):
            if i + L > len(words):
                break
            span = text[words[i].start():words[i + L - 1].end()]
            r = difflib.SequenceMatcher(None, span, a.strip(), autojunk=False).quick_ratio()
            if r >= 0.9 and r > best_r:
                r = difflib.SequenceMatcher(None, span, a.strip(), autojunk=False).ratio()
                if r > best_r:
                    best, best_r = span, r
    return best if best_r >= 0.9 else None


def apply_edits(text: str, edits) -> tuple[str, list[dict]]:
    """Apply [{"alt": substring, "neu": replacement}, ...]; edits whose 'alt' cannot be located are skipped."""
    applied = []
    for e in edits or []:
        if not isinstance(e, dict):
            continue
        a, b = str(e.get("alt") or e.get("old") or ""), str(e.get("neu") if e.get("neu") is not None else e.get("new") or "")
        a = _locate(text, a) or a if len(a) >= 3 else a
        if len(a) >= 3 and a in text and a != b:
            text = text.replace(a, b)      # every occurrence: a wrong term usually recurs ('maman de jour' twice)
            applied.append({"alt": a, "neu": b})
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r" +([,.])", r"\1", text)
    text = re.sub(r"(?m)^[ \t]+|[ \t]+$", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text, applied


def _is_length(p: str) -> bool:
    return p.startswith(("Der Text ist mit", "Le texte est trop long"))


def _better(new_rep: dict, old_rep: dict, new_text: str, old_text: str) -> bool:
    """A repair is kept if it removes problems; a shortening that still leaves the text above the maximum counts
    as progress when it cuts at least 3 % without adding any other problem."""
    if len(new_rep["problems"]) < len(old_rep["problems"]):
        return True
    other_new = [p for p in new_rep["problems"] if not _is_length(p)]
    other_old = [p for p in old_rep["problems"] if not _is_length(p)]
    return (len(other_new) <= len(other_old) and any(_is_length(p) for p in old_rep["problems"])
            and len(new_text.split()) <= 0.97 * len(old_text.split()))


def write_one(c, src: S.Source, lang: str, *, exclude_case: str | None = None, anchor: str | None = None,
              anchor_lang: str | None = None, k: int = K_SHOTS, model: str | None = None,
              progress: Callable[[str], None] | None = None, use_feedback: bool = True,
              notes: dict | None = None) -> dict:
    """Generate, post-edit, verify and (if needed) repair one language version. No DB writes."""
    t0 = time.time()
    model = model or _model()
    calls = 0
    shape = style.shape(src, notes)
    shots = fewshot.select(c, src, k=k, exclude_case=exclude_case, lang=lang, use_feedback=use_feedback, shape=shape)
    n_words = style.length_target(lang, [len(s[lang].split()) for s in shots], src, notes)
    src_lang = src.language if src.language in ("de", "fr") else "de"
    terms = style.relevant_terms(src.body, src_lang if src_lang != lang else lang, lang, exclude_case=exclude_case,
                                 suva_party=src.suva_party or src.insurer_name == "Suva")
    learned = lessons.for_prompt(c, lang) if use_feedback else []
    learned_terms = lessons.terms(c, lang) if use_feedback else []
    messages = [{"role": "system", "content": prompts.system_prompt(lang, shots, src, terms, n_words, shape,
                                                                    learned=[x["rule"] for x in learned])},
                {"role": "user", "content": prompts.user_prompt(lang, src, anchor=anchor, anchor_lang=anchor_lang,
                                                                 notes=notes, n_words=n_words, shape=shape)}]
    if progress:
        progress(Step(f"{lang.upper()}: Entwurf wird geschrieben" if lang == "de" else f"{lang.upper()}: rédaction du projet",
                      "step_draft", lang=lang.upper()))
    raw = llm.chat(messages, model=model, max_tokens=WRITER_MAX_TOKENS); calls += 1
    if _degenerate(raw):
        raw = llm.chat(messages, model=model, max_tokens=WRITER_MAX_TOKENS, temperature=0.3); calls += 1
    text, fixes = style.fixup(_clean_reply(raw), lang, src.language)
    text, dropped = style.drop_dates(text, lang, verify.calendar_dates(text, notes))
    if dropped:
        fixes.append("calendar dates removed: " + ", ".join(dropped))
    text, trimmed = style.trim_procedure(text)
    if trimmed:
        fixes.append("procedure-only sentences removed: " + " | ".join(trimmed))
    shot_texts = [x[lang] for x in shots]
    formulaic = fewshot.formulaic_ngrams(c, lang)
    chk = lambda t: verify.check(t, src, lang, n_words, notes=notes, shots=shot_texts, formulaic=formulaic)
    rep = chk(text)
    repaired = False
    if rep["problems"]:
        if progress:
            progress(Step(f"{lang.upper()}: Korrektur ({len(rep['problems'])} Befunde)" if lang == "de"
                          else f"{lang.upper()}: correction ({len(rep['problems'])} constats)",
                          "step_repair", lang=lang.upper(), n=len(rep["problems"])))
        try:
            obj = llm.chat_json(prompts.edit_prompt(lang, src, text, rep["problems"]), model=model, max_tokens=900)
            calls += 1
            fixed, applied = apply_edits(text, obj.get("edits") if isinstance(obj, dict) else None)
            fixed, fixes2 = style.fixup(fixed, lang, src.language)
            rep2 = chk(fixed)
            if applied and _better(rep2, rep, fixed, text) and len(fixed.split()) > 0.5 * len(text.split()):
                rep2["repaired_from"] = rep["problems"]
                rep2["edits"] = applied
                text, rep, fixes, repaired = fixed, rep2, fixes + fixes2, True
        except (llm.LLMError, ValueError) as e:
            rep["warnings"].append(f"repair failed: {e}")
    review_rep = None
    if REVIEW:
        if progress:
            progress(Step(f"{lang.upper()}: Selbstprüfung am Urteil" if lang == "de" else f"{lang.upper()}: autocontrôle sur l'arrêt",
                          "step_review", lang=lang.upper()))
        hints = [f"«{x[:200]}»" for x in rep.get("copied_from_examples", [])]
        reviewed, review_rep = review.review(text, src, lang, hints=hints, model=model)
        calls += 1
        if review_rep["applied"]:
            fixed, fixes3 = style.fixup(reviewed, lang, src.language)
            rep3 = chk(fixed)
            if len(rep3["problems"]) <= len(rep["problems"]):
                rep3["repaired_from"] = rep.get("repaired_from")
                rep3["edits"] = rep.get("edits")
                text, rep, fixes = fixed, rep3, fixes + fixes3
            else:   # the correction broke a deterministic check: keep the draft, show the findings instead
                review_rep["unconfirmed"] = review_rep["applied"] + review_rep["unconfirmed"]
                review_rep["applied"] = []
                review_rep["reverted"] = True
    text, dropped = style.drop_dates(text, lang, verify.calendar_dates(text, notes))
    if dropped:
        fixes.append("calendar dates removed after repair: " + ", ".join(dropped))
    text, trimmed = style.trim_procedure(text)
    if trimmed:
        fixes.append("procedure-only sentences removed after repair: " + " | ".join(trimmed))
    text, n_closed = style.close_citations(text)
    if n_closed:
        fixes.append(f"full stop added after {n_closed} reference(s)")
    text, qualified = verify.qualify_outcome(text, src, lang)
    if qualified:
        fixes.append("outcome qualified: 'soweit darauf einzutreten ist' / 'dans la mesure où il est recevable'")
    text, appended = verify.ensure_outcome(text, src, lang)
    text, deduped = verify.dedupe_outcome(text)
    if deduped:
        fixes.append("duplicate outcome sentence removed")
    text, closing = style.closing_line(text, src, lang)
    text, terms_applied = lessons.apply_terms(text, learned_terms)
    if terms_applied:
        fixes.append(f"learned terms applied: {terms_applied}")
    rep = {**chk(text), "repaired_from": rep.get("repaired_from"), "edits": rep.get("edits")}
    if review_rep is not None:
        rep["review"] = review_rep
    if GROUNDING:
        try:
            g = grounding.check(text, src, lang, model=model); calls += 1
            rep["grounding"] = g
            rep["notices"] += [w for w in grounding.warnings(g, lang) if not w.startswith(("Satz am Urteil prüfen (Zahlen",
                                                                                         "Phrase à vérifier dans l'arrêt (chiffres"))]
        except (llm.LLMError, ValueError) as e:
            rep["warnings"].append(f"grounding failed: {e}")
    meta = {
        "pipeline": PIPELINE_VERSION, "model": model,
        "mode": ("plan" if notes else "direct") + ("+anchor" if anchor else ""),
        "anchor_lang": anchor_lang if anchor else None, "source_language": src.language,
        "fewshot": [{"case_number": s["case_number"], "kind": s["kind"], "author": s.get("author"),
                     "similarity": s["similarity"], "native": s.get("native")} for s in shots],
        "checks": verify.checklist(rep, lang, notes),
        "length_target": dict(zip(("target", "min", "max"), n_words)), "shape": shape,
        "terms_in_prompt": len(terms),
        "verification": rep, "fixups": fixes, "repaired": repaired, "outcome_appended": appended,
        "closing_line": closing,
        "eckdaten": {"appellant": src.appellant, "respondent": src.respondent, "suva_party": src.suva_party,
                     "outcome": src.outcome, "remand": src.remand, "judges": src.judges,
                     "lower_court": src.lower_court},
        "lessons": {"in_prompt": [x["lid"] for x in learned], "applied": terms_applied},
        "llm_calls": calls, "seconds": round(time.time() - t0, 1),
    }
    return {"title": S.make_title(src.case_number, src.decision_date, lang), "text": text, "meta": meta}


def generate(c, decision_id: str, langs=("de", "fr"), *, mode: str = DEFAULT_MODE, exclude_case: str | None = None,
             anchors: dict | None = None, model: str | None = None,
             on_progress: Callable[[str], None] | None = None, use_feedback: bool = True) -> dict:
    """Both language versions for one decision (no DB writes). `anchors` = existing texts per language
    (e.g. a lawyer-edited DE version) that the other language is aligned to.

    Modes: 'plan' (default) = case note first, then DE and FR written in parallel from the same checked note;
    'anchor' = judgement language first, other language aligned to it (sequential);
    'parallel' = DE and FR written independently."""
    src = S.load(c, decision_id)
    anchors = dict(anchors or {})
    out: dict = {}
    langs = list(langs)
    if mode == "plan":
        t0 = time.time()
        if on_progress:
            on_progress(Step("Analyse des Urteils / analyse de l'arrêt", "step_analyse"))
        notes = None
        try:
            notes = analysis.analyse(src, model=model)
        except (llm.LLMError, ValueError) as e:   # degrade gracefully to direct writing
            if on_progress:
                on_progress(Step(f"Analyse fehlgeschlagen, direkte Redaktion / analyse impossible ({e})", "step_analyse_failed"))
        t_notes = round(time.time() - t0, 1)

        def run_plan(l):
            other = [x for x in ("de", "fr") if x != l][0]
            anchor = anchors.get(other) if other not in langs else None
            r = write_one(c, src, l, exclude_case=exclude_case, model=model, progress=on_progress,
                          use_feedback=use_feedback, notes=notes, anchor=anchor,
                          anchor_lang=other if anchor else None)
            return l, r
        with ThreadPoolExecutor(max_workers=len(langs)) as ex:
            for l, r in ex.map(run_plan, langs):
                r["meta"]["analysis"] = ({k: notes.get(k) for k in ("lang", "question", "key_point", "novelty", "facts",
                                                                   "principles", "application", "outcome", "form", "reasoning", "remarks",
                                                                   "checks")} if notes else None)
                r["meta"]["analysis_seconds"] = t_notes
                r["meta"]["llm_calls"] += 1 if notes else 0
                out[l] = r
        _cross_check(out)
        return out
    if mode == "parallel" or len(langs) == 1 and not anchors:
        def run(l):
            return l, write_one(c, src, l, exclude_case=exclude_case, model=model, progress=on_progress,
                                use_feedback=use_feedback)
        with ThreadPoolExecutor(max_workers=len(langs)) as ex:
            for l, r in ex.map(run, langs):
                out[l] = r
        return out
    # anchor mode: write the judgement's own language first, align the other one to it
    primary = src.language if src.language in ("de", "fr") else "de"
    order = sorted(langs, key=lambda l: l != primary)
    for l in order:
        other = [x for x in ("de", "fr") if x != l][0]
        anchor = (out.get(other) or {}).get("text") or anchors.get(other)
        out[l] = write_one(c, src, l, exclude_case=exclude_case, anchor=anchor, anchor_lang=other if anchor else None,
                           model=model, progress=on_progress, use_feedback=use_feedback)
    return out


def _cross_check(out: dict) -> None:
    """DE and FR are written from the same note and should cite the same considerations: show divergences."""
    if not ("de" in out and "fr" in out):
        return
    rd = set(S.cited_considerations(out["de"]["text"]))
    rf = set(S.cited_considerations(out["fr"]["text"]))
    only_de, only_fr = sorted(rd - rf), sorted(rf - rd)
    if not (only_de or only_fr):
        return
    for l in ("de", "fr"):
        msg = ((f"DE und FR zitieren nicht dieselben Erwägungen — nur DE: {', '.join(only_de) or '–'}; "
                f"nur FR: {', '.join(only_fr) or '–'}") if l == "de" else
               (f"Les versions DE et FR ne citent pas les mêmes considérants — seulement DE : {', '.join(only_de) or '–'} ; "
                f"seulement FR : {', '.join(only_fr) or '–'}"))
        out[l]["meta"]["checks"].append({"level": "warn", "text": msg})
        out[l]["meta"]["verification"].setdefault("notices", []).append(msg)


def recheck(c, decision_id: str, lang: str, text: str, meta: dict) -> dict:
    """Re-run the deterministic checks (verify.check: references, articles, outcome, figures, terms, length) on a
    lawyer-edited text and return the updated meta. No LLM call. The AI draft's report described another text, so
    it is replaced; the Apertus passage check (grounding) is dropped, not carried over. If the judgement can't be
    read, the stale report is removed rather than shown as if it applied."""
    meta = dict(meta)
    meta.pop("checks", None)
    meta.pop("verification", None)
    try:
        src = S.load(c, decision_id)
        lt = meta.get("length_target") or {}
        n_words = (lt["target"], lt["min"], lt["max"]) if all(lt.get(k) for k in ("target", "min", "max")) else None
        notes = meta.get("analysis") or None
        rep = verify.check(text, src, lang, n_words, notes=notes)
    except Exception as e:  # noqa: BLE001 - a failed check must not block saving the lawyer's text
        meta["recheck_error"] = str(e)[:200]
        return meta
    rep["checked"] = "edited_text"
    meta["verification"], meta["checks"] = rep, verify.checklist(rep, lang, notes)
    meta.pop("recheck_error", None)
    return meta


def changed_sentences(text: str, meta: dict) -> list[str]:
    """Checkable sentences of `text` that are not in the AI draft: what the lawyer wrote or rewrote."""
    draft = (meta.get("ai_draft") or {}).get("text")
    before = set(grounding.sentences(draft)) if draft else set()
    return [s for s in grounding.sentences(text) if s not in before]


def _passage_problem(sentence: str, lang: str) -> str:
    s = sentence[:220]
    return (f"Apertus fand im Urteil keine Stelle, die diesen Satz belegt – bitte prüfen: «{s}»" if lang == "de" else
            f"Apertus n'a trouvé dans l'arrêt aucun passage qui étaye cette phrase – à vérifier : « {s} »")


def passage_check(c, decision_id: str, langs=("de", "fr"), force: bool = False,
                  on_progress: Callable[[str], None] | None = None) -> dict:
    """After a lawyer's save: Apertus names the supporting passage for every sentence the lawyer added or changed
    (grounding.locate), code verifies the quote is in the judgement. Only changed sentences are checked: on whole
    AI drafts this check flagged a third of all sentences, mostly correct ones (docs/audit/grounding_eval.json).
    Results are cached per sentence in meta["passage_cache"]; a flag is added to the verification problems.
    The stored text is re-read before writing, so a save made meanwhile is checked too (up to 3 rounds)."""
    src = S.load(c, decision_id)
    out: dict = {}
    for lang in langs:
        for _ in range(3):
            row = c.execute("SELECT text, status, meta FROM summaries WHERE id=? AND lang=?",
                            (decision_id, lang)).fetchone()
            if not row or not row["text"] or (row["status"] == "generated" and not force):
                break   # no summary, or an untouched AI draft: nothing written by the lawyer to check
            text, meta = row["text"], json.loads(row["meta"] or "{}")
            todo = changed_sentences(text, meta)
            cache = dict(meta.get("passage_cache") or {})
            ask = [s for s in todo if s not in cache]
            if ask:
                if on_progress:
                    on_progress(Step(f"{lang.upper()}: {len(ask)} Satz/Sätze am Urteil prüfen" if lang == "de"
                                     else f"{lang.upper()}: {len(ask)} phrase(s) vérifiée(s) dans l'arrêt",
                                     "step_passages", lang=lang.upper(), n=len(ask)))
                for r in grounding.locate(text, src, lang, sents=ask):
                    cache[r["sentence"]] = {k: r.get(k) for k in ("quote", "where", "quote_score")}
            flags = [s for s in todo if (cache.get(s) or {}).get("quote_score", 0) < grounding.MIN_QUOTE]
            now = c.execute("SELECT text, meta FROM summaries WHERE id=? AND lang=?", (decision_id, lang)).fetchone()
            if not now or now["text"] != text:
                continue   # saved again while Apertus was reading: check the new text
            meta = json.loads(now["meta"] or "{}")
            meta["passage_cache"] = {s: cache[s] for s in todo if s in cache}  # keep only sentences still in the text
            rep = meta.get("verification") or {"problems": [], "warnings": [], "notices": []}
            prefix = _passage_problem("", lang).split("«")[0]
            rep["problems"] = [p for p in rep.get("problems", []) if not p.startswith(prefix)]
            rep["problems"] += [_passage_problem(s, lang) for s in flags]
            rep["passages"] = {"checked": len(todo), "flagged": flags}
            meta["verification"] = rep
            c.execute("UPDATE summaries SET meta=? WHERE id=? AND lang=? AND text=?",
                      (json.dumps(meta, ensure_ascii=False), decision_id, lang, text))
            c.commit()
            out[lang] = {"checked": len(todo), "flagged": len(flags)}
            break
    return out


# ------------------------------------------------------------------ public API
def _stored(c, decision_id: str) -> dict:
    out = {}
    for r in c.execute("SELECT lang, title, text, status, meta FROM summaries WHERE id=?", (decision_id,)):
        meta = json.loads(r["meta"] or "{}")
        meta["status"] = r["status"]
        out[r["lang"]] = {"title": r["title"], "text": r["text"], "meta": meta}
    return out


def summarize_decision(c, decision_id: str, langs=("de", "fr"), force: bool = False,
                       on_progress: Callable[[str], None] | None = None, mode: str = DEFAULT_MODE,
                       keep_edited: bool = False) -> dict:
    """Generate (or return the stored) DE/FR summaries of one decision and store them.

    Returns {"de": {"title", "text", "meta"}, "fr": {...}}; meta carries the verification report
    ("checks" for display, "verification" in detail), the case note ("analysis"), the few-shots used,
    timings and the status. Without `force`, stored summaries are returned as they are. A summary whose
    status is 'edited' or 'approved' is never overwritten unless force=True (and, with keep_edited=True,
    not even then); a kept lawyer version is used as the alignment anchor for the other language."""
    langs = tuple(langs)
    stored = _stored(c, decision_id)
    if not force and all(l in stored for l in langs):
        return {l: stored[l] for l in langs}
    protected = {l for l, v in stored.items() if v["meta"].get("status") in ("edited", "approved")}
    todo = [l for l in langs if (force and not (keep_edited and l in protected)) or l not in stored]
    if not todo:
        return {l: stored[l] for l in langs}
    anchors = {l: v["text"] for l, v in stored.items() if l not in todo}
    t0 = time.time()
    gen = generate(c, decision_id, todo, mode=mode, anchors=anchors, on_progress=on_progress)
    for r in gen.values():
        r["meta"]["total_seconds"] = round(time.time() - t0, 1)
    for l, r in gen.items():
        if l in protected:   # a lawyer's text is replaced: keep it in the feedback log
            old = stored[l]
            store.add_feedback(c, decision_id, "summary_replaced", {
                "lang": l, "status": old["meta"].get("status"), "before": {"title": old["title"], "text": old["text"]}})
        store.upsert_summary(c, decision_id, l, title=r["title"], text=r["text"], model=r["meta"]["model"],
                             meta=r["meta"])
    if on_progress:
        on_progress(Step("fertig / terminé", "step_done"))
    res = {**{l: stored[l] for l in langs if l in stored and l not in gen}, **gen}
    for l in res:
        res[l]["meta"].setdefault("status", "generated")
    return {l: res[l] for l in langs if l in res}


def _top_ids(c, pool: str, n: int) -> list[str]:
    # same order as suva.triage.core.rank_key / results/predictions_q2_2026.csv
    rows = c.execute("""SELECT t.id FROM triage t JOIN decision_pools p ON p.id = t.id
                        JOIN decisions d ON d.id = t.id
                        LEFT JOIN overrides o ON o.id = t.id
                        WHERE p.pool = ? AND coalesce(o.relevant, 1) != 0
                        ORDER BY coalesce(o.score, t.score) DESC, t.rule_score DESC,
                                 d.decision_date DESC, d.case_number LIMIT ?""", (pool, n)).fetchall()
    return [r[0] for r in rows]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="suva summarize", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids", nargs="*", default=[], help="decision ids (or case numbers like 8C_179/2025)")
    ap.add_argument("--pool", help="pool name, e.g. q2-2026 (with --top)")
    ap.add_argument("--top", type=int, default=10, help="N highest triage scores in --pool")
    ap.add_argument("--force", action="store_true", help="regenerate stored summaries (lawyer-edited/approved ones are kept)")
    ap.add_argument("--overwrite-edited", action="store_true", help="with --force: also overwrite edited/approved ones")
    ap.add_argument("--langs", default="de,fr")
    ap.add_argument("--mode", default=DEFAULT_MODE, choices=("plan", "anchor", "parallel"))
    ap.add_argument("--workers", type=int, default=4, help="decisions processed concurrently")
    ap.add_argument("--eval", action="store_true", help="leave-one-out evaluation on the 55 examples")
    args, rest = ap.parse_known_args(argv)
    if args.eval:
        from . import evaluate
        return evaluate.main(rest + (["--mode", args.mode] if "--mode" not in rest else []))
    c = store.connect()
    ids = []
    for x in args.ids:
        if c.execute("SELECT 1 FROM decisions WHERE id=?", (x,)).fetchone():
            ids.append(x)
        else:
            r = c.execute("SELECT id FROM decisions WHERE case_number=? ORDER BY decision_date DESC", (x,)).fetchone()
            if r:
                ids.append(r[0])
            else:
                print(f"unknown decision {x!r}", file=sys.stderr)
    if args.pool:
        top = _top_ids(c, args.pool, args.top)
        if not top:
            print(f"no triage scores for pool {args.pool!r} yet", file=sys.stderr)
        ids += [i for i in top if i not in ids]
    if not ids:
        ap.print_help(); return 2
    langs = tuple(args.langs.split(","))

    def one(did):
        cc = store.connect()
        t = time.time()
        r = summarize_decision(cc, did, langs=langs, force=args.force, mode=args.mode,
                               keep_edited=not args.overwrite_edited)
        probs = sum(len(v["meta"].get("verification", {}).get("problems", [])) for v in r.values())
        print(f"{did}: {', '.join(f'{l}={len(v['text'].split())}w' for l, v in r.items())} "
              f"open problems={probs} ({time.time() - t:.0f}s)", flush=True)
        return r

    res = llm.pmap(one, ids, workers=max(1, min(args.workers, config.LLM_CONCURRENCY)))
    errs = [(i, e) for i, e in zip(ids, res) if isinstance(e, Exception)]
    for i, e in errs:
        print(f"FAILED {i}: {type(e).__name__}: {e}", file=sys.stderr)
    print(f"done: {len(ids) - len(errs)}/{len(ids)}; llm usage {llm.usage}")
    return 1 if errs else 0
