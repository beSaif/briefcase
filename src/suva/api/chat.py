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


def _suva_in_parties(d: dict) -> bool | None:
    """True/False when the ruling's own list of parties says; None when it has none."""
    pm = _PARTIES.search(d.get("header") or "")
    return bool(_SUVA.search(pm.group(1))) if pm else None


def _line(d: dict, t: dict | None, lang: str, why_chars: int = 260) -> str:
    """One ruling as plain prose, so the model has nothing table-like to copy."""
    head = f"{d['case_number']}, decided {d['decision_date']}"
    if t and t.get("score") is not None:
        head += f", score {round(t['score'])} ({BAND.get(t.get('band'), '?')} list)"
    head += f", written in {d.get('language') or '?'}."
    out = [head, f"Subject: {d.get('title') or d.get('subject_area') or '?'}."]
    facts = _signals(t)
    party = _suva_in_parties(d)
    if party is not None:  # the ruling's own list of parties beats the triage signal
        facts = [f for f in facts if not f.startswith("Suva ")]
        facts.insert(0, "Suva is a party" if party else "Suva is not a party")
    res = _outcome(d)
    if res:  # the precise result replaces the triage's rougher "appeal (partly) upheld" / "dismissed"
        facts = [f for f in facts if not f.startswith("appeal ")]
    if facts:
        out.append("Facts: " + "; ".join(facts) + ".")
    if res:
        out.append(res)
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


_PARTIES = re.compile(r"(?:Verfahrensbeteiligte|Participants à la procédure|Partecipanti al procedimento|Parties|Parti)"
                      r"\s+(.*?)\s+(?:Gegenstand|Objet|Oggetto)\b", re.S)
_RULED = re.compile(r"(?:erkennt das Bundesgericht|le Tribunal fédéral prononce|il Tribunale federale pronuncia)\s*:?\s*(.*)", re.S | re.I)


def _record(d: dict) -> str:
    """Who was on which side and what the court ordered, copied from the ruling: the model must not guess
    who appealed or who won."""
    out = []
    m = _PARTIES.search(d.get("header") or "")
    if m:
        out.append("Parties: " + re.sub(r"\s+", " ", m.group(1))[:420])
    disp = d.get("dispositive") or ""
    m = _RULED.search(disp)
    ruled = re.sub(r"\s+", " ", (m.group(1) if m else disp)).strip()
    if ruled:
        out.append("Court's order: " + ruled[:360])
    return "\n  ".join(out)


_SUVA = re.compile(r"\b(Suva|SUVA|INSAI|CNA)\b|Unfallversicherungsanstalt|nationale suisse d'assurance|nazionale svizzero di assicurazione")
_AGAINST = re.compile(r"\b(gegen|contre|contro)\b")
_RESULTS = [  # first matching wins: "partly" before "upheld"
    ("not entered", r"nicht eingetreten|irrecevable|n'est pas entré|inammissibile|non entra"),
    ("partly upheld", r"teilweise gutgeheissen|partiellement admis|parzialmente accolto"),
    ("upheld", r"gutgeheissen|\badmis\b|\baccolto\b"),
    ("dismissed", r"abgewiesen|rejeté|respinto"),
    ("written off", r"abgeschrieben|rayée du rôle|stralciat"),
]


def _outcome(d: dict) -> str:
    """The result in plain words, worked out from the court's order and the side Suva was on, so the
    model never has to infer who won."""
    disp = d.get("dispositive") or ""
    m = _RULED.search(disp)
    order = re.sub(r"\s+", " ", m.group(1) if m else disp)
    # the item about the appeal itself ("1. Das Verfahren wird fortgesetzt. 2. Die Beschwerde wird abgewiesen.")
    items = [x for x in re.split(r"(?:^|\s)\d{1,2}\.\s", order) if re.search(r"Beschwerde|recours|ricorso", x, re.I)]
    result = next((name for x in items[:3] for name, rx in _RESULTS if re.search(rx, x, re.I)), None)
    if not result:
        return ""
    out = f"Outcome: appeal {result}."
    pm = _PARTIES.search(d.get("header") or "")
    parties = re.sub(r"\s+", " ", pm.group(1)) if pm else ""
    split = _AGAINST.search(parties)
    sm = _SUVA.search(parties)
    if sm and split:
        side = "appellant" if sm.start() < split.start() else "respondent"
        won = {("appellant", "upheld"): "Suva won", ("appellant", "partly upheld"): "Suva partly won",
               ("appellant", "dismissed"): "Suva lost", ("appellant", "not entered"): "Suva lost",
               ("respondent", "dismissed"): "Suva won", ("respondent", "not entered"): "Suva won",
               ("respondent", "upheld"): "Suva lost", ("respondent", "partly upheld"): "Suva partly lost"}
        out += f" Suva was the {side}" + (f"; {won[(side, result)]}." if (side, result) in won else ".")
    return out


def _open_ruling(c: sqlite3.Connection, d: dict, t: dict | None, lang: str, limit: int = RULING_CHARS) -> str:
    body = "\n\n".join(x for x in (d.get("facts"), d.get("considerations"), d.get("dispositive")) if x) or d.get("full_text") or ""
    if len(body) > limit:
        disp = d.get("dispositive") or ""
        body = body[: max(0, limit - len(disp) - 20)] + "\n[…]\n" + disp
    return "\n".join(x for x in (_line(d, t, lang, 600), _record(d), _summary(c, d["id"], lang, 2500), "Text:\n" + body) if x)


def build_context(c: sqlite3.Connection, decision_id: str | None, words: list[str], asked: list[str],
                  lang: str, earlier: list[str] | None = None) -> tuple[str, dict[str, str], dict]:
    """The text Apertus answers from, the case numbers it may cite (case -> id), and search stats."""
    known: dict[str, str] = {}
    blocks = [f"Counts (use these for any count): {_facts(c)}"]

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
        rec = _record(d)
        hit_lines.append("- " + _line(d, t, lang) + (f"\n  {rec}" if rec else "")
                         + (f"\n  Passage: {snip.strip()}" if snip else "") + (f"\n  {s}" if s else ""))
    if words:
        blocks.insert(1, f"Best matches for this question (full-text search for {', '.join(words)}: {total} of {n_pool} rulings match):\n"
                      + ("\n".join(hit_lines) or "(none)"))
    lines = []
    groups: dict[str, list[str]] = {}
    for r in important:
        known.setdefault(r["case_number"], r["id"])
        lines.append("- " + _line(r, r, lang, 220))
        res = _outcome(r)
        key = res.split("; ")[-1].rstrip(".") if "Suva was the" in res else (
            "Suva not a party" if _suva_in_parties(r) is False else "result for Suva unknown")
        groups.setdefault(key, []).append(r["case_number"])
    by_result = "; ".join(f"{k} ({len(v)}): {', '.join(v)}" for k, v in sorted(groups.items()))
    blocks.append("Important list (highest score first):\n" + "\n".join(lines)
                  + f"\nImportant list by result for Suva (complete, with counts; use it for who won or lost and how often): {by_result}")

    if decision_id:
        d, t = _get(c, decision_id)
        if d:
            known[d["case_number"]] = d["id"]
            blocks.append("Open ruling (the one on the user's screen; 'this ruling' means this one):\n"
                          + _open_ruling(c, d, t, lang))

    for case in asked:
        r = store.row(c, "SELECT id FROM decisions WHERE case_number=? ORDER BY decision_date DESC", (case,))
        if r and r["id"] != decision_id:
            d, t = _get(c, r["id"])
            known[case] = d["id"]
            blocks.append(f"Ruling asked about ({case}):\n" + _open_ruling(c, d, t, lang, 9000))

    # "the second one", "that ruling": the rulings the conversation already named, with their record
    named = []
    for case in [x for x in (earlier or []) if x not in asked][:6]:
        r = store.row(c, "SELECT id FROM decisions WHERE case_number=? ORDER BY decision_date DESC", (case,))
        if not r or r["id"] == decision_id:
            continue
        d, t = _get(c, r["id"])
        known.setdefault(case, d["id"])
        s = _summary(c, d["id"], lang, HIT_SUMMARY_CHARS)
        named.append("- " + _line(d, t, lang) + f"\n  {_record(d)}" + (f"\n  {s}" if s else ""))
    if named:
        blocks.append("Rulings named earlier in this conversation:\n" + "\n".join(named))

    return "\n\n".join(blocks), known, {"searched": n_pool if words else 0, "matched": total, "words": words}


def prepare(c: sqlite3.Connection, messages: list[dict], decision_id: str | None = None,
            lang: str = "en") -> tuple[list[dict], dict[str, str], dict[str, Any]]:
    """Messages for the answering call, the case numbers it may cite (case -> id), and what was searched."""
    history = [m for m in messages if m.get("role") in ("user", "assistant") and m.get("content", "").strip()][-8:]
    if not history or history[-1]["role"] != "user":
        raise ValueError("the last message must be the user's question")
    question = history[-1]["content"].strip()[:2000]
    if GREETING.match(question):  # a plain hello needs no search and no answering call
        return None, {}, {"scope": "ruling" if decision_id else "list", "searched": 0, "matched": 0, "words": [],
                          "canned": HELLO.get(lang, HELLO["en"])}
    asked = list(dict.fromkeys(CASE_RE.findall(question)))
    # the fast model's topic flag only skips the search; the answering model still decides (a greeting, or
    # "which briefing should I read" with no search words, is answered from the Important list)
    topic, words = _keywords(question, history[:-1])
    if not topic:
        words = []
    earlier = list(dict.fromkeys(x for m in reversed(history[:-1][-2:]) for x in CASE_RE.findall(m["content"])))
    context, known, stats = build_context(c, decision_id, words, asked, lang, earlier)

    searched = (f"a full-text search of all {stats['searched']} rulings for {', '.join(words)} "
                f"({stats['matched']} matched)") if stats["searched"] else "no full-text search"
    system = (
        "You are Apertus, the assistant inside Briefcase, where Suva's legal team reviews new rulings of the Swiss "
        "Federal Supreme Court (decided April to June 2026). The app sorts them into three lists: Important, Maybe "
        "and Set aside, by a 0-100 score of how much a ruling matters to Suva.\n"
        "Answer only from the material below, in the language of the user's latest question "
        f"(if that is unclear, in {LANG_NAME.get(lang, 'English')}).\n"
        "- Write plain, full sentences: two to five, or one sentence followed by a short list with lines starting "
        "'- '. No headings, no bold, and never copy the '|' lines of the material.\n"
        "- In a list, give each ruling its case number and a few words on what it is about. List at most 12; if "
        "more fit, give the number and say the rest can be asked for.\n"
        "- Name rulings by their case number exactly as written (like 8C_137/2025). Only use case numbers that "
        "appear in the material below.\n"
        "- Say Suva is a party only where a ruling's Facts say 'Suva is a party'; other insurers are not Suva.\n"
        "- Who won: use the ruling's 'Outcome' line as written. Who appealed: take it only from 'Parties' (Beschwerdeführer/recourant/ricorrente = "
        "appellant; Beschwerdegegner/intimé/opponente = respondent) and 'Court's order' (abgewiesen/rejeté/respinto "
        "= appeal dismissed; gutgeheissen/admis/accolto = upheld). If no Outcome is given, say you can't tell; "
        "never guess an outcome.\n"
        "- Check both the best matches and the Important list before saying nothing fits.\n"
        "- For any count, use the numbers given in Counts or in brackets; never count by yourself.\n"
        f"- If the material does not hold the answer, say so plainly and say what was looked at ({searched}). "
        "Never say a ruling does not exist.\n"
        "- 'Briefing', 'case', 'decision', 'Urteil' and 'arrêt' all mean a ruling. 'Which should I read' means: "
        "start with the highest scores on the Important list and say in a few words why.\n"
        "- A greeting or 'what can you do': answer in one or two sentences, without listing rulings: you find "
        "rulings on a topic, explain one, say who appealed and who won, and why it matters to Suva.\n"
        "- Only if the question is plainly unrelated to rulings or Swiss accident and social insurance law, say "
        "in one sentence that you only answer questions about the rulings in Briefcase.\n"
        "- Why a ruling matters to Suva: use its 'Why it matters' and Facts. A ruling between another accident "
        "insurer and an insured person still matters to Suva when it decides a UVG question, all the more when it "
        "is set for publication: it binds Suva's practice too. Never say a ruling on the Important list has no "
        "relevance for Suva.\n"
        "- Report what the rulings say; do not give legal advice of your own.\n"
        "- Never mention the material below, its headings or how you were given it; just answer.\n\n"
        f"MATERIAL\n{context}"
    )
    msgs = [{"role": "system", "content": system}]
    msgs += [{"role": m["role"], "content": m["content"][:1500]} for m in history[:-1]]
    msgs.append({"role": "user", "content": question})
    return msgs, known, {"scope": "ruling" if decision_id else "list", **stats}


ANSWER_KW = {"max_tokens": 1000, "temperature": 0.1}
GREETING = re.compile(r"^\s*(hi|hello|hey|hallo|grüezi|gruezi|guten (tag|morgen)|bonjour|salut|ciao|buongiorno|"
                      r"good (morning|afternoon))\s*[!.?]*\s*$", re.I)
HELLO = {
    "en": "Hello! Ask me about the April to June rulings: which ones to read first, rulings on a topic, who appealed "
          "and who won, or why a ruling matters to Suva.",
    "de": "Hallo! Fragen Sie mich zu den Urteilen von April bis Juni: welche Sie zuerst lesen sollten, Urteile zu "
          "einem Thema, wer Beschwerde führte und wer gewann, oder warum ein Urteil für die Suva wichtig ist.",
    "fr": "Bonjour ! Posez-moi vos questions sur les arrêts d'avril à juin : lesquels lire en premier, les arrêts sur "
          "un thème, qui a recouru et qui a gagné, ou pourquoi un arrêt compte pour la Suva.",
}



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
    text = stats.pop("canned", None) or llm.chat(msgs, **ANSWER_KW).strip()
    return {"answer": text, "cites": cites_in(c, text, known), **stats}
