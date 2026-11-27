"""Ask Apertus: questions about the rulings in Briefcase, answered by Apertus from the rulings themselves.

Two Apertus calls per question:
  1. the fast model turns the question into search words in German, French and Italian (the rulings'
     languages) and says whether the question is about rulings at all;
  2. the main model answers from a context built here: the counts per list (so it never counts by
     itself), the Important list, the ruling that is open on screen (full text), and the best full-text
     matches across the period.
Every case number in the answer is checked against the database and returned as a link.
"""
from __future__ import annotations

import re
import sqlite3
import unicodedata
from typing import Any

from .. import config, llm, store

POOL = "q2-2026-decided"
CASE_RE = re.compile(r"\b\d{1,2}[A-Z]_\d{1,4}/\d{4}\b")
LANG_NAME = {"en": "English", "de": "German", "fr": "French"}
BAND = {"high": "Important", "medium": "Maybe", "low": "Set aside"}
MAX_HITS = 6
RULING_CHARS = 18000       # full text of the open ruling sent to the model
HIT_SUMMARY_CHARS = 700


def _fold(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", s.casefold()) if not unicodedata.combining(ch))


def _keywords(question: str, history: list[dict]) -> tuple[bool, list[str]]:
    """Fast Apertus call: is it about rulings, and which words would the ruling texts contain?"""
    prev = " / ".join(m["content"][:300] for m in history[-2:] if m["role"] == "user")
    msgs = [
        {"role": "system", "content": (
            "You turn a question about rulings of the Swiss Federal Supreme Court into full-text search words. "
            "The rulings are written in German, French and Italian. Reply with JSON only: "
            '{"topic": true|false, "keywords": ["..."]}. '
            "topic is false only when the question has nothing to do with court rulings, Swiss social or accident "
            "insurance law, or a list of rulings. keywords: 4 to 10 single words or short legal terms in German, "
            "French and Italian that would appear in the ruling text (for example Kausalzusammenhang, causalité, "
            "causalità). No case numbers, no common words.")},
        {"role": "user", "content": (f"Earlier question: {prev}\n" if prev else "") + f"Question: {question}"},
    ]
    try:
        obj = llm.chat_json(msgs, model=config.LLM_FAST_NAME, max_tokens=160, retries=2)
    except llm.LLMError:
        raise
    except Exception:  # noqa: BLE001 - a bad keyword reply only costs the search, not the answer
        return True, []
    words = [str(w).strip() for w in (obj.get("keywords") or []) if str(w).strip()]
    return obj.get("topic", True) is not False, words[:12]


def _fts(words: list[str]) -> str:
    out = []
    for w in words:
        w = re.sub(r'["*()]', " ", w).strip()
        if not w:
            continue
        out.append(f'"{w}"' + ("*" if " " not in w and len(w) > 5 else ""))
    return " OR ".join(out)


def _search(c: sqlite3.Connection, words: list[str]) -> tuple[list[tuple[str, str]], int, list[str]]:
    """Best full-text matches in the period. Words found in more than a quarter of the rulings
    ("Urteil", "Unfall") would match everything, so they are dropped first."""
    sql_pool = "f.id IN (SELECT id FROM decision_pools WHERE pool=?)"
    n_pool = c.execute("SELECT count(*) FROM decision_pools WHERE pool=?", (POOL,)).fetchone()[0] or 1
    singles = list(dict.fromkeys(x for w in words for x in re.split(r"[\s/,;-]+", w) if len(x) >= 4))
    kept = []
    for w in singles:
        q1 = _fts([w])
        if not q1:
            continue
        try:
            df = c.execute(f"SELECT count(*) FROM search_fts f WHERE search_fts MATCH ? AND {sql_pool}",
                           (q1, POOL)).fetchone()[0]
        except sqlite3.OperationalError:
            continue
        if 0 < df <= n_pool * 0.25:
            kept.append(w)
    q = _fts(kept)
    if not q:
        return [], 0, kept
    try:
        total = c.execute(f"SELECT count(*) FROM search_fts f WHERE search_fts MATCH ? AND {sql_pool}",
                          (q, POOL)).fetchone()[0]
        hits = c.execute(f"""SELECT f.id, snippet(search_fts, 3, '', '', '…', 40) FROM search_fts f
                             WHERE search_fts MATCH ? AND {sql_pool}
                             ORDER BY bm25(search_fts, 0.0, 10.0, 4.0, 1.0) LIMIT ?""",
                         (q, POOL, MAX_HITS)).fetchall()
    except sqlite3.OperationalError:
        return [], 0, kept
    return [(r[0], r[1]) for r in hits], total, kept


def _facts(c: sqlite3.Connection) -> str:
    rows = dict(c.execute("""SELECT coalesce(t.band, 'none'), count(*) FROM decision_pools p
                             LEFT JOIN triage t ON t.id = p.id WHERE p.pool=? GROUP BY 1""", (POOL,)).fetchall())
    total = sum(rows.values())
    lo, hi = c.execute("""SELECT min(d.decision_date), max(d.decision_date) FROM decision_pools p
                          JOIN decisions d ON d.id = p.id WHERE p.pool=?""", (POOL,)).fetchone()
    approved = c.execute("""SELECT count(DISTINCT s.id) FROM summaries s JOIN decision_pools p ON p.id = s.id
                            WHERE p.pool=? AND s.status='approved'""", (POOL,)).fetchone()[0]
    parts = [f"{total} rulings decided {lo} to {hi}"] + [f"{BAND[b]}: {rows.get(b, 0)}" for b in ("high", "medium", "low")]
    if rows.get("none"):
        parts.append(f"not scored: {rows['none']}")
    parts.append(f"summaries approved by the legal team: {approved}")
    return "; ".join(parts)


def _why(t: dict | None, case: str, lang: str) -> str:
    if not t:
        return ""
    text = (t.get("explanation_fr") if lang == "fr" else None) or t.get("explanation_de") or ""
    return re.sub(rf"^{re.escape(case)}\s*[:–—-]\s*", "", text.strip())


SIGNAL_FACTS = {
    "suva_party": "Suva is a party",
    "suva_appellant": "Suva brought the appeal",
    "suva_mentioned_only": "Suva is mentioned but is not a party",
    "insurer_party_uv": "another accident insurer (not Suva) is a party",
    "insurer_party": "another insurer (not Suva) is a party",
    "starred": "set for publication",
    "five": "decided by five judges",
    "admitted": "appeal (partly) upheld",
    "rejected": "appeal dismissed",
}


def _signals(t: dict | None) -> list[str]:
    import json
    try:
        sig = json.loads((t or {}).get("signals") or "[]")
    except (TypeError, ValueError):
        return []
    keys = {s.get("key") for s in sig if s.get("value") not in (None, False, 0)}
    if "suva_party" in keys or "suva_appellant" in keys:
        keys.discard("suva_mentioned_only")
    return [v for k, v in SIGNAL_FACTS.items() if k in keys]


def _line(d: dict, t: dict | None, lang: str, why_chars: int = 260) -> str:
    """One ruling as plain prose, so the model has nothing table-like to copy."""
    head = f"{d['case_number']}, decided {d['decision_date']}"
    if t and t.get("score") is not None:
        head += f", score {round(t['score'])} ({BAND.get(t.get('band'), '?')} list)"
    head += f", written in {d.get('language') or '?'}."
    out = [head, f"Subject: {d.get('title') or d.get('subject_area') or '?'}."]
    facts = _signals(t)
    if facts:
        out.append("Facts: " + "; ".join(facts) + ".")
    why = _why(t, d["case_number"], lang)
    if why:
        out.append(f"Why it matters: {why[:why_chars]}")
    return " ".join(out)


def _summary(c: sqlite3.Connection, did: str, lang: str, chars: int) -> str:
    rows = {r["lang"]: r for r in store.rows(c, "SELECT lang, title, text, status FROM summaries WHERE id=?", (did,))}
    s = rows.get("fr" if lang == "fr" else "de") or next(iter(rows.values()), None)
    if not s:
        return ""
    return f"Summary ({s['lang']}, {s['status']}): {s['title']}\n{s['text'][:chars]}"


def _get(c: sqlite3.Connection, did: str) -> tuple[dict | None, dict | None]:
    d = store.row(c, "SELECT * FROM decisions WHERE id=?", (did,))
    t = store.row(c, "SELECT * FROM triage WHERE id=?", (did,)) if d else None
    return d, t


def _open_ruling(c: sqlite3.Connection, d: dict, t: dict | None, lang: str) -> str:
    body = "\n\n".join(x for x in (d.get("facts"), d.get("considerations"), d.get("dispositive")) if x) or d.get("full_text") or ""
    if len(body) > RULING_CHARS:
        disp = d.get("dispositive") or ""
        body = body[: RULING_CHARS - len(disp) - 20] + "\n[…]\n" + disp
    return "\n".join(x for x in (_line(d, t, lang, 600), _summary(c, d["id"], lang, 2500), "Text:\n" + body) if x)


def build_context(c: sqlite3.Connection, decision_id: str | None, words: list[str], asked: list[str],
                  lang: str) -> tuple[str, dict[str, str], dict]:
    """The text Apertus answers from, the case numbers it may cite (case -> id), and search stats."""
    known: dict[str, str] = {}
    blocks = [f"FACTS (use these for any count): {_facts(c)}"]

    hits, total, words = _search(c, words)
    n_pool = c.execute("SELECT count(*) FROM decision_pools WHERE pool=?", (POOL,)).fetchone()[0]
    important = store.rows(c, """SELECT d.*, t.score, t.band, t.explanation_de, t.explanation_fr, t.signals FROM decision_pools p
                                 JOIN decisions d ON d.id = p.id JOIN triage t ON t.id = p.id
                                 WHERE p.pool=? AND t.band='high' ORDER BY t.score DESC""", (POOL,))
    # Important rulings whose subject or reason holds a search word come first: the full-text ranking
    # alone can bury the one ruling the question is really about.
    stems = [_fold(w)[:max(5, len(w) - 2)] for w in words]
    first = [(r["id"], "") for r in important
             if stems and any(st in _fold(f"{r.get('title') or ''} {_why(r, r['case_number'], 'de')}") for st in stems)]
    hits = (first + [h for h in hits if h[0] not in {f[0] for f in first}])[:MAX_HITS + 2]
    hit_lines = []
    for did, snip in hits:
        if did == decision_id:
            continue
        d, t = _get(c, did)
        if not d:
            continue
        known.setdefault(d["case_number"], did)
        s = _summary(c, did, lang, HIT_SUMMARY_CHARS)
        hit_lines.append("- " + _line(d, t, lang) + (f"\n  Passage: {snip.strip()}" if snip else "")
                         + (f"\n  {s}" if s else ""))
    if words:
        blocks.insert(1, f"BEST MATCHES FOR THIS QUESTION (full-text search for {', '.join(words)}: {total} of {n_pool} rulings match):\n"
                      + ("\n".join(hit_lines) or "(none)"))
    lines = []
    for r in important:
        known.setdefault(r["case_number"], r["id"])
        lines.append("- " + _line(r, r, lang, 220))
    blocks.append("IMPORTANT LIST (highest score first):\n" + "\n".join(lines))

    if decision_id:
        d, t = _get(c, decision_id)
        if d:
            known[d["case_number"]] = d["id"]
            blocks.append("OPEN RULING (the one on the user's screen; 'this ruling' means this one):\n"
                          + _open_ruling(c, d, t, lang))

    for case in asked:
        r = store.row(c, "SELECT id FROM decisions WHERE case_number=? ORDER BY decision_date DESC", (case,))
        if r and r["id"] != decision_id:
            d, t = _get(c, r["id"])
            known[case] = d["id"]
            blocks.append(f"RULING ASKED ABOUT ({case}):\n" + _open_ruling(c, d, t, lang)[:9000])

    return "\n\n".join(blocks), known, {"searched": n_pool if words else 0, "matched": total, "words": words}


def prepare(c: sqlite3.Connection, messages: list[dict], decision_id: str | None = None,
            lang: str = "en") -> tuple[list[dict], dict[str, str], dict[str, Any]]:
    """Messages for the answering call, the case numbers it may cite (case -> id), and what was searched."""
    history = [m for m in messages if m.get("role") in ("user", "assistant") and m.get("content", "").strip()][-8:]
    if not history or history[-1]["role"] != "user":
        raise ValueError("the last message must be the user's question")
    question = history[-1]["content"].strip()[:2000]
    asked = list(dict.fromkeys(CASE_RE.findall(question)))
    topic, words = _keywords(question, history[:-1])
    context, known, stats = build_context(c, decision_id, words if topic else [], asked, lang)

    searched = (f"a full-text search of all {stats['searched']} rulings for {', '.join(words)} "
                f"({stats['matched']} matched)") if stats["searched"] else "no full-text search"
    system = (
        "You are Apertus, the assistant inside Briefcase, where Suva's legal team reviews new rulings of the Swiss "
        "Federal Supreme Court (decided April to June 2026). The app sorts them into three lists: Important, Maybe "
        "and Set aside, by a 0-100 score of how much a ruling matters to Suva.\n"
        f"Answer in {LANG_NAME.get(lang, 'English')}, only from the CONTEXT below.\n"
        "- Write plain, full sentences: two to five, or one sentence followed by a short list with lines starting "
        "'- '. No headings, no bold, and never copy the CONTEXT's '|' lines.\n"
        "- In a list, give each ruling its case number and a few words on what it is about. List at most 12; if "
        "more fit, give the number and say the rest can be asked for.\n"
        "- Name rulings by their case number exactly as written (like 8C_137/2025). Only use case numbers that "
        "appear in the CONTEXT.\n"
        "- Say Suva is a party only where a ruling's Facts say 'Suva is a party'; other insurers are not Suva.\n"
        "- Check both the BEST MATCHES and the IMPORTANT LIST before saying nothing fits.\n"
        "- For any count, use FACTS. Do not count by yourself beyond the lists shown.\n"
        f"- If the CONTEXT does not hold the answer, say so plainly and say what was looked at ({searched}). "
        "Never say a ruling does not exist.\n"
        "- If the question is not about these rulings or Swiss accident and social insurance case law, answer in "
        "one sentence that you only answer questions about the rulings in Briefcase.\n"
        "- Report what the rulings say; do not give legal advice of your own.\n"
        "- Never mention the CONTEXT, FACTS, lists of facts or how you were given this information; just answer.\n\n"
        f"CONTEXT\n{context}"
    )
    msgs = [{"role": "system", "content": system}]
    msgs += [{"role": m["role"], "content": m["content"][:1500]} for m in history[:-1]]
    msgs.append({"role": "user", "content": question})
    return msgs, known, {"scope": "ruling" if decision_id else "list", **stats}


ANSWER_KW = {"max_tokens": 1000, "temperature": 0.1}


def cites_in(c: sqlite3.Connection, text: str, known: dict[str, str]) -> list[dict]:
    """Every case number in the answer that exists in the database, with what the link needs."""
    cites, seen = [], set()
    for case in CASE_RE.findall(text):
        if case in seen:
            continue
        seen.add(case)
        did = known.get(case)
        if not did:
            r = store.row(c, "SELECT id FROM decisions WHERE case_number=? ORDER BY decision_date DESC", (case,))
            did = r["id"] if r else None
        if not did:
            continue
        d, t = _get(c, did)
        cites.append({"id": did, "case_number": case, "title": d.get("title") if d else None,
                      "score": round(t["score"]) if t and t.get("score") is not None else None,
                      "band": t.get("band") if t else None})
    return cites


def answer(c: sqlite3.Connection, messages: list[dict], decision_id: str | None = None, lang: str = "en") -> dict[str, Any]:
    msgs, known, stats = prepare(c, messages, decision_id, lang)
    text = llm.chat(msgs, **ANSWER_KW).strip()
    return {"answer": text, "cites": cites_in(c, text, known), **stats}
