"""Other-language residue that the accent-based detector in verify.py cannot see: words carried over from a
French or Italian judgement into the German summary ('ophtalmologisch', 'concierge', 'Chef de salle') or from a
German / Italian judgement into the French one ('piastrelliste').

A word of the summary is flagged when it is not in a vocabulary of the target language (built once per process
from the judgements in var/suva.db written in that language, plus the human example summaries) and the judgement
itself, written in another language, contains the same word or a word with the same first seven letters.
No LLM; if the database is not available the check is skipped.
"""
from __future__ import annotations

import functools
import re

from .. import store

N_DECISIONS = 4000          # judgements per language for the vocabulary (~1-3 s, once per process)
_WORD = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿœŒ]{5,}")
# Latin and international terms that legitimately occur in both languages
_OK = {"futuro", "nunc", "ante", "sine", "quo", "talus", "lumbago", "mobiliar", "status", "causa", "contrario",
       "fortiori", "neurolyse", "antalgischer", "antalgisch"}


@functools.lru_cache(maxsize=2)
def vocabulary(lang: str) -> frozenset:
    try:
        c = store.connect()
        v: set[str] = set()
        for (t,) in c.execute("SELECT coalesce(facts,'') || ' ' || coalesce(considerations,'') FROM decisions "
                              "WHERE language=? ORDER BY rowid LIMIT ?", (lang, N_DECISIONS)):
            v.update(w.lower() for w in _WORD.findall(t))
        for (t,) in c.execute(f"SELECT text_{'de' if lang == 'de' else 'fr'} FROM examples"):
            v.update(w.lower() for w in _WORD.findall(t or ""))
        return frozenset(v)
    except Exception:       # no database (unit tests, pasted text without a store): skip the check
        return frozenset()


def residue(text: str, lang: str, source_text: str, source_lang: str) -> tuple[list[str], list[str]]:
    """Words of `text` (in `lang`) that look carried over from the other-language `source_text`:
    (copied verbatim from the judgement, sharing only the first seven letters with a word of it)."""
    if source_lang == lang or lang not in ("de", "fr"):
        return [], []
    vocab = vocabulary(lang)
    if not vocab:
        return [], []
    src_words = {w.lower() for w in _WORD.findall(source_text or "")}
    src_prefix = {w[:7] for w in src_words if len(w) >= 8}
    same, similar = [], []
    for w in dict.fromkeys(_WORD.findall(text or "")):
        lw = w.lower()
        if w.isupper() or lw in vocab or lw in _OK:
            continue
        if re.search(r"\b" + re.escape(w) + r"\s+[A-Z]\.", source_text or ""):
            continue                       # part of an anonymised name ('Rehaklinik E.', 'Clinique B.')
        if lw in src_words:
            same.append(w)
        elif len(lw) >= 8 and lw[:7] in src_prefix:
            similar.append(w)
    return same, similar
