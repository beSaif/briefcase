"""Lessons learned from a lawyer's edits: edit -> separate changes -> proposed rule -> lawyer confirms -> used.

    scan_decision(c, did)   find the decision's unscanned summary edits and propose lessons (background job)
    for_prompt(c, lang)     the active rules for the writer prompt of `lang`
    apply_terms(text, ...)  the active terminology lessons, applied word-for-word to a new draft

A lesson is never used before a lawyer confirms it (status 'candidate' -> 'active'). Apertus only proposes:
it sorts each change of an edit into fact / terminology / style / structure and phrases a general rule for
the ones that are not about this case only. Fact corrections never become a rule, because the next ruling
has other facts. Without a model (no key, model error) a one-to-three-word replacement without digits is
still proposed as a terminology lesson; the lawyer decides whether it is one.
"""
from __future__ import annotations

import difflib
import json
import re
import sqlite3
import threading

from .. import llm, store

KINDS = ("terminology", "style", "structure")
STATUSES = ("candidate", "active", "dismissed", "retired")
MAX_CHANGES = 8          # changes per edit sent to the model
MAX_PROMPT_RULES = 15    # active rules in one writer prompt (newest first)
MAX_RULE_CHARS = 300
CONTEXT_WORDS = 12
MERGE_GAP = 1           # changes one equal word apart are one change ("Die kantonale Vorinstanz" -> "Das kantonale
                        # Gericht"), unless either has a number: a term fix next to a date fix stays two changes


_lock = threading.Lock()   # one scan at a time, so two jobs never propose the same lesson twice


# ---------------------------------------------------------------- 1) the separate changes of an edit
def _groups(a: list[str], b: list[str]) -> list[list[int]]:
    """[i1, i2, j1, j2] word ranges of the changes between word lists a and b, touching ones merged."""
    digits = lambda i1, i2, j1, j2: any(ch.isdigit() for w in a[i1:i2] + b[j1:j2] for ch in w)
    groups: list[list[int]] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        g = groups[-1] if groups else None
        if g and i1 - g[1] <= MERGE_GAP and j1 - g[3] <= MERGE_GAP and (
                (i1 == g[1] and j1 == g[3]) or not (digits(*g) or digits(i1, i2, j1, j2))):
            g[1], g[3] = i2, j2
        else:
            groups.append([i1, i2, j1, j2])
    return groups


def changes(before: str, after: str) -> list[dict]:
    """Word-level changes (see _groups for which neighbours are merged), each with some context."""
    a, b = before.split(), after.split()
    return [{"old": " ".join(a[i1:i2]), "new": " ".join(b[j1:j2]),
             "context": " ".join(b[max(0, j1 - CONTEXT_WORDS):j1]) + " [" + " ".join(b[j1:j2]) + "] "
                        + " ".join(b[j2:j2 + CONTEXT_WORDS])}
            for i1, i2, j1, j2 in _groups(a, b)]


def segments(before: str, after: str) -> list[dict]:
    """The edited text as runs for display, numbered like changes(): {"text"} unchanged, {"n", "old", "new"}
    changed. Whitespace and paragraph breaks are kept (each run carries its trailing whitespace)."""
    ta, tb = re.findall(r"\S+\s*", before.strip()), re.findall(r"\S+\s*", after.strip())
    a, b = [x.strip() for x in ta], [x.strip() for x in tb]
    out: list[dict] = []
    j = 0
    for n, (i1, i2, j1, j2) in enumerate(_groups(a, b), 1):
        if j1 > j:
            out.append({"text": "".join(tb[j:j1])})
        old, new = "".join(ta[i1:i2]), "".join(tb[j1:j2])
        last = new or old
        out.append({"n": n, "old": old.strip(), "new": new.strip(), "tail": last[len(last.rstrip()):]})
        j = j2
    if j < len(tb):
        out.append({"text": "".join(tb[j:])})
    return out


# ---------------------------------------------------------------- 2) the model sorts them and proposes rules
def _prompt(lang: str, chs: list[dict]) -> list[dict]:
    listing = "\n".join(f'{i}. removed: «{c["old"][:400]}»\n   inserted: «{c["new"][:400]}»\n   context: …{c["context"][:500]}…'
                        for i, c in enumerate(chs, 1))
    system = (
        "You help a Swiss accident insurer (Suva) learn from its lawyers. A lawyer corrected an AI-written "
        f"{'German' if lang == 'de' else 'French'} summary of a Federal Supreme Court judgement. For each numbered "
        "change decide its kind:\n"
        "- fact: corrects what this case is about (a party, role, date, amount, outcome, consideration number, a "
        "statement of the court). Applies to this case only.\n"
        "- terminology: a legal term or abbreviation the lawyer prefers in general (e.g. «Einspracheentscheid» "
        "instead of «Einspruchsentscheid»).\n"
        "- style: wording or tone the lawyer prefers in general.\n"
        "- structure: order, paragraphing, length, what belongs in which part.\n"
        "For terminology, style and structure write the general rule the lawyer applied, as one short imperative "
        "sentence a writer can follow on any other judgement, once in German (rule_de) and once in French "
        "(rule_fr). Say only what to write instead of what (quote the words); do not add a reason the lawyer did not "
        "give. Never mention this case's parties, facts, dates or numbers in a rule. Set general=false when "
        "the change cannot be stated as such a rule. For terminology also give term_old and term_new exactly as "
        "they appear in removed and inserted.\n"
        'Answer only with JSON: {"changes": [{"n": 1, "kind": "fact|terminology|style|structure", "general": true, '
        '"rule_de": "...", "rule_fr": "...", "term_old": "", "term_new": ""}]}'
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": listing}]


def _fallback(ch: dict) -> dict | None:
    """Without a model: a short word replacement without digits may be a terminology preference."""
    o, n = ch["old"].strip(" .,;:()«»\"„“"), ch["new"].strip(" .,;:()«»\"„“")
    if not o or not n or o == n or re.search(r"\d", o + n) or len(o.split()) > 3 or len(n.split()) > 3:
        return None
    return {"kind": "terminology", "term_old": o, "term_new": n,
            "rule_de": f"«{n}» statt «{o}» schreiben.", "rule_fr": f"Écrire « {n} » au lieu de « {o} »."}


def _clean(item: dict, ch: dict) -> dict | None:
    kind = str(item.get("kind") or "").lower()
    if kind not in KINDS or item.get("general") is False:
        return None
    rd, rf = (str(item.get(k) or "").strip()[:MAX_RULE_CHARS] for k in ("rule_de", "rule_fr"))
    if not rd and not rf:
        return None
    out = {"kind": kind, "rule_de": rd or rf, "rule_fr": rf or rd, "term_old": None, "term_new": None}
    to, tn = str(item.get("term_old") or "").strip(), str(item.get("term_new") or "").strip()
    if kind == "terminology":
        if to and tn and to != tn and to in ch["old"] and tn in ch["new"]:
            out["term_old"], out["term_new"] = to, tn
        else:   # no exact term pair: keep it as a written rule, nothing is replaced mechanically
            out["kind"] = "style"
    return out


def propose(before: str, after: str, lang: str, model: str | None = None) -> tuple[list[dict], str, list[dict]]:
    """For one edit: (lessons, how, labels). how: 'model' | 'rules' | 'none'. labels: one per change of
    changes(), {"n", "old", "new", "kind"} with kind fact | terminology | style | structure | other | unchecked.
    Each lesson carries the number `n` of the change it came from."""
    chs = changes(before, after)
    labels = [{"n": i, "old": c["old"], "new": c["new"], "kind": "unchecked"} for i, c in enumerate(chs, 1)]
    if not chs:
        return [], "none", labels
    sent = chs[:MAX_CHANGES]
    out = []
    try:
        obj = llm.chat_json(_prompt(lang, sent), model=model, max_tokens=1200)
        items = obj.get("changes") if isinstance(obj, dict) else None
        if not isinstance(items, list):
            raise ValueError("no 'changes' list")
        for lb in labels[:len(sent)]:
            lb["kind"] = "other"
        for it in items:
            if not isinstance(it, dict):
                continue
            try:
                n = int(it.get("n"))
                ch = sent[n - 1]
            except (TypeError, ValueError, IndexError):
                continue
            k = str(it.get("kind") or "").lower()
            labels[n - 1]["kind"] = k if k in KINDS + ("fact",) else "other"
            les = _clean(it, ch)
            if les:
                labels[n - 1]["kind"] = les["kind"]
                out.append({**les, "n": n, "old": ch["old"], "new": ch["new"]})
        return out, "model", labels
    except (llm.LLMError, ValueError):
        for n, ch in enumerate(sent, 1):
            les = _fallback(ch)
            if les:
                labels[n - 1]["kind"] = les["kind"]
                out.append({**les, "n": n, "old": ch["old"], "new": ch["new"]})
        return out, "rules", labels


def manual(change: dict, lang: str) -> dict:
    """A lesson the lawyer asks for on a change the scan kept to the ruling (rule text to be reworded by them)."""
    o, n = change["old"], change["new"]
    if not o or not n:
        return {"kind": "structure", "rule_de": "", "rule_fr": "", "term_old": None, "term_new": None}
    return {"kind": "style", "rule_de": f"«{n}» statt «{o}» schreiben.", "rule_fr": f"Écrire « {n} » au lieu de « {o} ».",
            "term_old": None, "term_new": None}


# ---------------------------------------------------------------- 3) store, without duplicates
def _norm(s: str | None) -> str:
    return re.sub(r"\W+", " ", (s or "").casefold()).strip()


def _same(c: sqlite3.Connection, les: dict, lang: str) -> dict | None:
    """An earlier lesson that says the same thing: the same swap of words (whatever the model wrote as the rule),
    the same term pair, or the same rule text. Rules in use come first, so a repeat counts toward the kept rule."""
    pair = (_norm(les.get("old")), _norm(les.get("new")))
    rows = store.rows(c, """SELECT * FROM lessons WHERE lang IN (?, 'both')
                            ORDER BY CASE status WHEN 'active' THEN 0 WHEN 'candidate' THEN 1 ELSE 2 END, lid""", (lang,))
    for r in rows:
        if any(pair) and (_norm(r["old"]), _norm(r["new"])) == pair:
            return r
        if les.get("term_old") and _norm(r["term_old"]) == _norm(les["term_old"]) and _norm(r["term_new"]) == _norm(les.get("term_new")):
            return r
        if r["kind"] == les["kind"] and any(_norm(r[k]) and _norm(r[k]) == _norm(les.get(k)) for k in ("rule_de", "rule_fr")):
            return r
    return None


def add(c: sqlite3.Connection, les: dict, did: str, lang: str, fid: int) -> int:
    t = store.now()
    cur = c.execute("""INSERT INTO lessons(kind, lang, rule_de, rule_fr, old, new, term_old, term_new, status,
                                           source_id, source_lang, source_fid, seen, created_at, updated_at, why)
                       VALUES(?,?,?,?,?,?,?,?,'candidate',?,?,?,1,?,?,?)""",
                    (les["kind"], lang, les["rule_de"], les["rule_fr"], les["old"][:600], les["new"][:600],
                     les.get("term_old"), les.get("term_new"), did, lang, fid, t, t, les.get("why")))
    return cur.lastrowid


def scan_decision(c: sqlite3.Connection, did: str, force: bool = False, model: str | None = None) -> dict:
    """Propose lessons for every summary edit of `did` not looked at yet (force: look at all again)."""
    with _lock:
        done = {r[0] for r in c.execute("SELECT fid FROM lesson_scans WHERE id=?", (did,))}
        edits = store.rows(c, "SELECT fid, payload FROM feedback WHERE id=? AND kind='summary_edit' ORDER BY fid", (did,))
        new = repeated = 0
        how_used = set()
        for e in edits:
            if e["fid"] in done and not force:
                continue
            p = json.loads(e["payload"] or "{}")
            before, after, lang = ((p.get("before") or {}).get("text") or ""), ((p.get("after") or {}).get("text") or ""), p.get("lang")
            props, how, labels = (propose(before, after, lang, model) if before and after and before != after
                                  and lang in ("de", "fr") else ([], "none", []))
            how_used.add(how)
            t = store.now()
            for les in props:
                old = _same(c, les, lang)
                if old:
                    lid = old["lid"]
                    if old["source_fid"] != e["fid"]:
                        c.execute("UPDATE lessons SET seen=seen+1, updated_at=? WHERE lid=?", (t, lid))
                        repeated += 1
                else:
                    lid = add(c, les, did, lang, e["fid"])
                    new += 1
                labels[les["n"] - 1]["lid"] = lid
            c.execute("INSERT OR REPLACE INTO lesson_scans(fid, id, lessons, how, scanned_at, changes) VALUES(?,?,?,?,?,?)",
                      (e["fid"], did, len(props), how, t, json.dumps(labels, ensure_ascii=False)))
            c.commit()
    return {"new": new, "repeated": repeated, "how": ",".join(sorted(how_used)) or "none"}


# ---------------------------------------------------------------- 4) used in new summaries
def _active(c: sqlite3.Connection, lang: str) -> list[dict]:
    return store.rows(c, """SELECT * FROM lessons WHERE status='active' AND lang IN (?, 'both')
                            ORDER BY updated_at DESC, lid DESC""", (lang,))


def for_prompt(c: sqlite3.Connection, lang: str) -> list[dict]:
    """[{lid, rule}] for the writer prompt: written rules first, then terminology, at most MAX_PROMPT_RULES."""
    rows = _active(c, lang)
    rows.sort(key=lambda r: r["kind"] == "terminology")
    out = []
    for r in rows[:MAX_PROMPT_RULES]:
        rule = (r["rule_de"] if lang == "de" else r["rule_fr"]) or r["rule_de"] or r["rule_fr"]
        if rule:
            out.append({"lid": r["lid"], "rule": rule})
    return out


def terms(c: sqlite3.Connection, lang: str) -> list[dict]:
    """Active terminology lessons with a word pair, for apply_terms()."""
    return [{"lid": r["lid"], "old": r["term_old"], "new": r["term_new"]} for r in _active(c, lang)
            if r["kind"] == "terminology" and r["term_old"] and r["term_new"]]


def apply_terms(text: str, pairs: list[dict]) -> tuple[str, list[int]]:
    """Replace each whole-word occurrence of a learned term. Returns (text, lids that changed something)."""
    used = []
    for p in pairs:
        pat = re.compile(r"(?<!\w)" + re.escape(p["old"]) + r"(?!\w)")
        text, n = pat.subn(p["new"], text)
        if n:
            used.append(p["lid"])
    return text, used


def usage(c: sqlite3.Connection) -> dict[int, int]:
    """lid -> number of summaries whose writer prompt carried the lesson."""
    out: dict[int, int] = {}
    for (meta,) in c.execute("SELECT meta FROM summaries WHERE meta LIKE '%\"lessons\"%'"):
        try:
            ids = set((json.loads(meta).get("lessons") or {}).get("in_prompt") or [])
            ids |= set((json.loads(meta).get("lessons") or {}).get("applied") or [])
        except (TypeError, ValueError, AttributeError):
            continue
        for i in ids:
            out[i] = out.get(i, 0) + 1
    return out
