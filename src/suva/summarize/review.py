"""Apertus self-check of a finished draft against the judgement (one call per language, run in the DE and FR
writer threads in parallel).

The model is asked only for clear errors of substance (wrong fact, wrong role, reversed rule, lower court or
party presented as the Federal Court, statement not in the judgement), each with the exact span of the summary,
a replacement for that span and a verbatim quote from the judgement as evidence. A correction is applied only if

  * the span occurs in the draft,
  * the evidence quote is found in the judgement (source.quote_score >= MIN_EVIDENCE: verbatim up to
    punctuation; a paraphrase or an invented quote fails),
  * the replacement is not much longer than the span and does not touch the closing outcome sentence.

Everything else the model reports is kept as 'unconfirmed' and shown to the lawyer as a warning, never applied.
The caller re-runs the deterministic verifier on the corrected text and keeps the draft if that gets worse.

Status: OFF by default (pipeline.REVIEW, env SUVA_SUM_REVIEW=1). Tried on 8C_137/2025 and 8C_254/2025 (Nov 2026)
in two formats, this one (list errors with evidence) and a sentence-by-sentence verdict with a supporting quote
per sentence. Apertus 70B returned no error in either format, although the 8C_137 DE draft attributed the 5 %
integrity benefit to the insurer and said the cantonal court had confirmed the decisions (it had partly
admitted the appeal). In the sentence format it backed those sentences with quotes that are not in the
judgement. A check that cannot find known errors would only reassure the lawyer falsely, so the precision work
went into the case note (verbatim quotes, procedure steps) and the deterministic checks instead.
"""
from __future__ import annotations

import re

from .. import llm
from . import prompts
from . import source as S

REVIEW_MAX_TOKENS = 900
MIN_EVIDENCE = 0.6
MAX_ERRORS = 6


def _find_span(text: str, span: str) -> str | None:
    """The span as it occurs in `text` (exact, or up to whitespace / quote-mark differences)."""
    if not span or len(span) < 4:
        return None
    if span in text:
        return span
    pat = re.escape(re.sub(r"\s+", " ", span.strip())).replace(r"\ ", r"\s+")
    pat = pat.replace("'", "['’]").replace("’", "['’]")
    m = re.search(pat, text)
    return m.group(0) if m else None


def _outcome_paragraph(text: str) -> str:
    paras = [p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    return paras[-1] if paras else ""


def review(text: str, src: "S.Source", lang: str, hints: list[str] | None = None,
           model: str | None = None) -> tuple[str, dict]:
    """Returns (corrected text, report). report = {"applied": [...], "unconfirmed": [...], "raw": n}."""
    rep: dict = {"applied": [], "unconfirmed": [], "raw": 0}
    try:
        obj = llm.chat_json(prompts.review_prompt(lang, src, text, hints), model=model, max_tokens=REVIEW_MAX_TOKENS)
    except (llm.LLMError, ValueError) as e:
        rep["error"] = str(e)
        return text, rep
    errs = (obj.get("fehler") or obj.get("erreurs") or obj.get("errors") or []) if isinstance(obj, dict) else []
    rep["raw"] = len(errs)
    out = text
    last = _outcome_paragraph(text)
    for e in errs[:MAX_ERRORS]:
        if not isinstance(e, dict):
            continue
        span = str(e.get("zitat") or e.get("quote") or "").strip()
        new = str(e.get("korrektur") or e.get("correction") or "").strip()
        ev = str(e.get("beleg") or e.get("source") or "").strip().strip("«»\"„“ ")
        item = {"art": str(e.get("art") or ""), "zitat": span, "korrektur": new, "beleg": ev}
        found = _find_span(out, span)
        ev_score = S.quote_score(ev, src.body) if ev else 0.0
        item["evidence_score"] = round(ev_score, 2)
        ok = (found is not None and ev_score >= MIN_EVIDENCE and new and new != span
              and len(new.split()) <= 2 * len(span.split()) + 25 and found not in last)
        if ok:
            out = out.replace(found, new, 1)
            rep["applied"].append(item)
        elif span:
            item["reason"] = ("span not in text" if found is None else "evidence not found in judgement"
                              if ev_score < MIN_EVIDENCE else "touches outcome" if found in last else "no usable correction")
            rep["unconfirmed"].append(item)
    return out, rep
