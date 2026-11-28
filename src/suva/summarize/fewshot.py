"""Few-shot selection: the most similar human summaries (TF-IDF of the judgement against each example's DE+FR
summary pair), a preference for examples whose judgement is in the target language (their summary in that
language is the original, not a translation),
with a small prior for complete examples (facts + consideration refs + outcome) and a strong preference
for summaries a Suva lawyer edited or approved in the UI (the "learning from the expert" loop).

The judgement's own human summary is never selectable (same case number), and in evaluation the
caller passes `exclude_case` explicitly as well.
"""
from __future__ import annotations

import re
import threading

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from . import source as S

# similarity is normalised to [0, 1] per query (1 = most similar example); the priors are on that scale
EXPERT_BONUS = 1.5      # bonus for lawyer-approved / -edited summaries (learning from the expert) ...
MAX_EXPERT = 2          # ... but at most 2 of the k slots, so topical human examples stay in the prompt
QUALITY_WEIGHT = 0.15   # prior for examples showing the full house structure (facts, refs, outcome)
NATIVE_BONUS = 0.25     # the summary in the judgement's own language is the original; the other one is
                        # usually a translation (visible translationese), so prefer native ones per language
HEADNOTE_BONUS = 0.3    # for a 'leitsatz'-shaped summary: examples that open with the rule, not with the facts.
                        # The quality prior above rewards references + outcome line, which FRT's headnotes lack,
                        # so for that shape it is replaced by this bonus.

# the first sentence tells the case ('Der Versicherte erlitt …', 'Die Suva sprach …') rather than a rule
_FACT_OPEN = re.compile(r"\b(erlitt|verunfallte|bezog|beantragte|sprach|verneinte|stürzte|verletzt\w*|arbeitete|"
                        r"Ein(?:e)? (?:\w+ )?Versicherte[rn]?|Der Versicherte|Die Versicherte|Die Suva|Der Unfallversicherer|"
                        r"Die SWICA|Nach einem|Am \d|Im Jahr \d)")


def _headnote(de: str) -> bool:
    first = re.split(r"(?<=[.!?])\s+", (de or "").strip(), maxsplit=1)[0]
    return bool(first) and not _FACT_OPEN.search(first)

_lock = threading.Lock()
_cache: dict = {}


def _quality(de: str, fr: str) -> float:
    n = len(de.split())
    has_ref = bool(S.cited_considerations(de) or S.cited_considerations(fr))
    has_outcome = S.classify_outcome(de.strip().split("\n")[-1]) is not None
    return (has_ref + has_outcome + (100 <= n <= 400)) / 3


def _pool(c) -> list[dict]:
    """Human examples + expert-validated generated summaries."""
    items = []
    for r in c.execute("""SELECT e.case_number, e.decision_id, e.title, e.text_de, e.text_fr, e.author,
                                 d.title AS subject, d.language, coalesce(d.considerations, d.full_text, '') AS body
                          FROM examples e LEFT JOIN decisions d ON d.id = e.decision_id""").fetchall():
        r = dict(r)
        if not (r["text_de"] and r["text_fr"]):
            continue
        items.append({"key": "ex:" + r["case_number"], "case_number": r["case_number"], "decision_id": r["decision_id"],
                      "title": r["title"], "subject": r["subject"] or "", "lang": r["language"] or "",
                      "de": r["text_de"], "fr": r["text_fr"], "kind": "example", "author": r["author"],
                      "body": r["body"][:60000], "quality": _quality(r["text_de"], r["text_fr"]),
                      "headnote": _headnote(r["text_de"])})
    rows = c.execute("""SELECT s.id, s.lang, s.title, s.text, s.status, s.updated_at, d.case_number, d.title AS subject,
                               d.language, coalesce(d.considerations, d.full_text, '') AS body
                        FROM summaries s JOIN decisions d ON d.id = s.id
                        WHERE s.status IN ('edited', 'approved') AND length(s.text) > 40""").fetchall()
    by_id: dict = {}
    for r in rows:
        r = dict(r)
        e = by_id.setdefault(r["id"], {"key": "fb:" + r["id"], "case_number": r["case_number"], "decision_id": r["id"],
                                       "title": r["title"], "subject": r["subject"] or "", "lang": r["language"] or "",
                                       "de": "", "fr": "", "kind": "expert", "author": "Suva (UI)",
                                       "status": {}, "body": r["body"][:60000], "quality": 1.0})
        e[r["lang"]] = r["text"]
        e["status"][r["lang"]] = r["status"]
        if r["lang"] == "de":
            e["headnote"] = _headnote(r["text"])
    # an expert-validated summary supersedes the human example of the same case
    fb_cases = {e["case_number"] for e in by_id.values()}
    items = [i for i in items if i["case_number"] not in fb_cases] + list(by_id.values())
    return items


def _index(c):
    with _lock:
        # one sqlite connection is shared by the DE and FR writer threads: never iterate its cursors concurrently
        pool = _pool(c)
    sig = tuple(sorted((p["key"], len(p["de"]), len(p["fr"])) for p in pool))
    with _lock:
        if _cache.get("sig") == sig:
            return _cache["pool"], _cache["vec"], _cache["X"]
        # Match the judgement against the bilingual summary pair of each example (not against the example's
        # judgement): judgement-to-judgement TF-IDF only ever finds judgements in the same language, which
        # would hand the German writer of a French judgement only translated German summaries.
        docs = [p["de"] + "\n" + p["fr"] for p in pool]
        vec = TfidfVectorizer(sublinear_tf=True, ngram_range=(1, 2), min_df=1, max_features=200_000,
                              token_pattern=r"(?u)\b[\w'’-]{3,}\b", lowercase=True)
        vec.fit(docs + [p["body"] for p in pool])
        X = vec.transform(docs)
        _cache.update(sig=sig, pool=pool, vec=vec, X=X)
        return pool, vec, X


def select(c, src: "S.Source", k: int = 4, exclude_case: str | None = None, lang: str | None = None,
           use_feedback: bool = True, native_bonus: float | None = None, shape: str | None = None) -> list[dict]:
    """k most useful examples for `src`. If `lang` is given, only items having that language's text. With
    shape='leitsatz' (style.shape), examples that open with the rule are preferred over narrative ones."""
    pool, vec, X = _index(c)
    q = vec.transform([src.considerations[:60000] + "\n" + src.facts[:10000] + "\n" + src.title])
    sims = (X @ q.T).toarray().ravel()
    simn = sims / (sims.max() or 1.0)
    scores = []
    for i, p in enumerate(pool):
        if p["case_number"] in (src.case_number, exclude_case) or p["decision_id"] == src.id:
            continue
        if lang and not p.get(lang):
            continue
        if p["kind"] == "expert" and not use_feedback:
            continue
        nb = NATIVE_BONUS if native_bonus is None else native_bonus
        prior = HEADNOTE_BONUS * p.get("headnote", False) if shape == "leitsatz" else QUALITY_WEIGHT * p["quality"]
        s = simn[i] + prior + (EXPERT_BONUS if p["kind"] == "expert" else 0.0) \
            + (nb if lang and p["kind"] == "example" and p["lang"] == lang else 0.0)
        scores.append((s, i))
    scores.sort(reverse=True)
    # light diversity: skip near-duplicates of already chosen examples (MMR-style)
    chosen: list[int] = []
    for s, i in scores:
        if len(chosen) >= k:
            break
        if any(float((X[i] @ X[j].T).toarray()[0, 0]) > 0.8 for j in chosen):
            continue
        if pool[i]["kind"] == "expert" and sum(pool[j]["kind"] == "expert" for j in chosen) >= MAX_EXPERT:
            continue
        chosen.append(i)
    out = []
    for i in chosen:
        p = dict(pool[i]); p.pop("body", None)
        p["similarity"] = round(float(sims[i]), 3)
        p["native"] = bool(lang and p["lang"] == lang)
        out.append(p)
    return out



_form_cache: dict = {}


def formulaic_ngrams(c, lang: str, n: int = 7, min_docs: int = 3) -> set:
    """n-grams that occur in at least `min_docs` human summaries of `lang`: house formulae ('Das Bundesgericht
    erinnert daran, dass …'), not case content. verify.copied_passages ignores them."""
    from .verify import _TOK, _grams
    key = (lang, n, min_docs)
    with _lock:
        if key in _form_cache:
            return _form_cache[key]
        rows = c.execute(f"SELECT text_{'de' if lang == 'de' else 'fr'} FROM examples").fetchall()
    cnt: dict = {}
    for (t,) in rows:
        for g in _grams([x.lower() for x in _TOK.findall(t or "")], n):
            cnt[g] = cnt.get(g, 0) + 1
    out = {g for g, k in cnt.items() if k >= min_docs}
    with _lock:
        _form_cache[key] = out
    return out
