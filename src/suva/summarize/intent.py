"""What the lawyer meant by an edit: instruction -> revised text, and edit + reason -> intention -> lesson.

    learn(c, did)           background job after a save: every pending intent of `did` (see save_summary)
    revise(...)             Apertus applies the lawyer's instruction ("make it more formal") to the summary
    understand(...)         Apertus states what the lawyer wants and why, as a general rule if there is one

A save opens an intent when the lawyer gave Apertus an instruction (a line they wrote under the summary, or
typed in the save dialog) or said why they changed the text. The intention becomes a lesson of kind
'intention', a candidate like every other lesson: it is never used before the lawyer keeps it. Without a model
nothing is revised, and the instruction or reason itself is proposed as the rule, in the lawyer's words.
"""
from __future__ import annotations

import json
import sqlite3

from .. import llm, store
from . import lessons as L

MAX_IN = 1000           # characters of an instruction or a reason
MIN_KEEP = 0.3          # a revision shorter than this share of the text lost content: not used


def _lang_name(lang: str) -> str:
    return "German" if lang == "de" else "French"


# ---------------------------------------------------------------- 1) apply the instruction
def _revise_prompt(title: str, text: str, instruction: str, reason: str, lang: str) -> list[dict]:
    ln = _lang_name(lang)
    system = (
        f"You revise a {ln} summary of a Swiss Federal Supreme Court judgement, written for the lawyers of Suva, "
        "the Swiss accident insurer. Apply the lawyer's instruction to the summary: change the wording, length or "
        "order as it asks, throughout the text, so the lawyer sees the difference. Keep every fact, party role, "
        "date, amount, article, consideration reference (E. / consid.) and the outcome exactly as they are, unless "
        "the instruction explicitly asks to change them. Do not add anything that is not in the summary. Keep the "
        f"language ({ln}) and the paragraph breaks unless the instruction asks otherwise. Change the title only if "
        'the instruction concerns it. Answer only with JSON: {"title": "...", "text": "..."}'
    )
    user = (f"Instruction: «{instruction}»\n" + (f"Reason the lawyer gave: «{reason}»\n" if reason else "")
            + f"\nTitle: {title}\n\nSummary:\n<<<\n{text}\n>>>")
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def revise(title: str, text: str, instruction: str, reason: str, lang: str, model: str | None = None) -> dict:
    """{title, text} of the summary with the instruction applied. Raises llm.LLMError or ValueError."""
    obj = llm.chat_json(_revise_prompt(title, text, instruction, reason, lang), model=model,
                        max_tokens=max(1200, len(text) // 2 + 600))
    new = str((obj or {}).get("text") or "").strip() if isinstance(obj, dict) else ""
    if not new or len(new) < MIN_KEEP * len(text):
        raise ValueError("revision empty or much shorter than the summary")
    return {"title": str(obj.get("title") or "").strip() or title, "text": new}


# ---------------------------------------------------------------- 2) what the lawyer wants, and why
def _understand_prompt(chs: list[dict], instruction: str, reason: str, lang: str) -> list[dict]:
    ln = _lang_name(lang)
    listing = "\n".join(f'{i}. removed: «{c["old"][:300]}»  inserted: «{c["new"][:300]}»'
                        for i, c in enumerate(chs[:L.MAX_CHANGES], 1)) or "(no changes to the text itself)"
    system = (
        f"A lawyer of Suva, the Swiss accident insurer, worked on an AI-written {ln} summary of a Federal Supreme "
        "Court judgement. Work out the lawyer's intention: what they want summaries to be like, and why they asked "
        "for this change. Use their instruction and their reason first; the changes they made to the text show "
        "the rest.\n"
        f"- intention: one sentence in {ln}, saying what the lawyer wants (e.g. «Die Zusammenfassung soll förmlicher "
        "formuliert sein.» / «Le résumé doit être rédigé dans un registre plus formel.»).\n"
        f"- why: one sentence in {ln}, the purpose behind it: what the change achieves for the reader. Take the "
        "lawyer's reason when they gave one. Otherwise give a purpose only if the instruction or the changes state "
        "or clearly imply it; if not, answer an empty string. Never restate the intention or the instruction as "
        "the reason, and never invent a purpose, an audience or a place of publication.\n"
        "- general: true if the intention should guide other summaries too; false if it is only about this "
        "case (a wrong fact, date, party or outcome).\n"
        "- rule_de, rule_fr: the intention as one short imperative rule a writer can follow on any other "
        "judgement, in German and in French. Never mention this case's parties, facts, dates or numbers.\n"
        'Answer only with JSON: {"intention": "...", "why": "...", "general": true, "rule_de": "...", "rule_fr": "..."}'
    )
    user = ((f"Instruction to Apertus: «{instruction}»\n" if instruction else "")
            + (f"Reason the lawyer gave: «{reason}»\n" if reason else "")
            + f"Changes to the text:\n{listing}")
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _fallback(instruction: str, reason: str) -> dict | None:
    """Without a model: the lawyer's own words are the rule. Nothing to say without an instruction or reason."""
    said = instruction or reason
    if not said:
        return None
    return {"intention": said, "why": reason if instruction else "", "general": True,
            "rule_de": said, "rule_fr": said}


def understand(before: str, after: str, instruction: str, reason: str, lang: str,
               model: str | None = None) -> tuple[dict | None, str]:
    """({intention, why, general, rule_de, rule_fr} | None, how). how: 'model' | 'rules'."""
    try:
        obj = llm.chat_json(_understand_prompt(L.changes(before, after), instruction, reason, lang),
                            model=model, max_tokens=600)
        if not isinstance(obj, dict) or not str(obj.get("intention") or "").strip():
            raise ValueError("no intention")
        cut = lambda k, n=L.MAX_RULE_CHARS: str(obj.get(k) or "").strip()[:n]
        rd, rf = cut("rule_de"), cut("rule_fr")
        return {"intention": cut("intention", 400), "why": cut("why", 400) or reason[:400],
                "general": obj.get("general") is not False and bool(rd or rf),
                "rule_de": rd or rf, "rule_fr": rf or rd}, "model"
    except (llm.LLMError, ValueError):
        return _fallback(instruction, reason), "rules"


# ---------------------------------------------------------------- 3) the job
def _summary(c: sqlite3.Connection, did: str, lang: str) -> dict | None:
    return store.row(c, "SELECT * FROM summaries WHERE id=? AND lang=?", (did, lang))


def _save_revision(c: sqlite3.Connection, did: str, lang: str, cur: dict, rev: dict, fid: int, instruction: str) -> None:
    meta = json.loads(cur["meta"] or "{}")
    try:
        from .pipeline import recheck
        meta = recheck(c, did, lang, rev["text"], meta)
    except ImportError:
        meta = {k: v for k, v in meta.items() if k not in ("checks", "verification")}
    store.upsert_summary(c, did, lang, title=rev["title"], text=rev["text"], status="edited",
                         model=cur.get("model") or "", meta=meta)
    # not a summary_edit: the lessons scan learns from the lawyer's own words, not from Apertus's rewrite
    store.add_feedback(c, did, "summary_revise", {
        "lang": lang, "fid": fid, "instruction": instruction,
        "before": {"title": cur["title"], "text": cur["text"]}, "after": rev})


def _lesson(c: sqlite3.Connection, did: str, lang: str, fid: int, got: dict, instruction: str, reason: str) -> int:
    les = {"kind": "intention", "rule_de": got["rule_de"], "rule_fr": got["rule_fr"], "why": got.get("why") or None,
           "old": "", "new": (instruction or reason)[:600], "term_old": None, "term_new": None}
    old = L._same(c, les, lang)
    if old and old["kind"] == "intention":   # an intention never counts toward a word-level lesson
        if old["source_fid"] != fid:
            c.execute("UPDATE lessons SET seen=seen+1, updated_at=? WHERE lid=?", (store.now(), old["lid"]))
        return old["lid"]
    return L.add(c, les, did, lang, fid)


def learn(c: sqlite3.Connection, did: str, force: bool = False, model: str | None = None) -> dict:
    """Handle every pending intent of `did`: revise the text if asked, then propose the intention as a lesson."""
    revised = learned = 0
    for it in store.rows(c, "SELECT * FROM intents WHERE id=? AND status='pending' ORDER BY fid", (did,)):
        fid, lang = it["fid"], it["lang"]
        instruction, reason = it["instruction"] or "", it["reason"] or ""
        f = store.row(c, "SELECT payload FROM feedback WHERE fid=?", (fid,))
        p = json.loads((f or {}).get("payload") or "{}")
        before = (p.get("before") or {}).get("text") or ""
        base = p.get("after") or {}
        upd: dict = {"status": "done", "base": json.dumps(base, ensure_ascii=False)}
        if instruction:
            cur = _summary(c, did, lang)
            if not cur or cur["text"].strip() != (base.get("text") or "").strip():
                upd["revise_error"] = "stale"          # the lawyer saved again since: keep their newer text
            else:
                try:
                    rev = revise(cur["title"] or "", cur["text"], instruction, reason, lang, model)
                    if rev["text"] == cur["text"].strip() and rev["title"] == (cur["title"] or ""):
                        upd["revise_error"] = "unchanged"   # Apertus found the text already does what was asked
                    else:
                        _save_revision(c, did, lang, cur, rev, fid, instruction)
                        upd["revised"] = json.dumps(rev, ensure_ascii=False)
                        revised += 1
                except llm.LLMError:
                    upd["revise_error"] = "llm_error"
                except ValueError:
                    upd["revise_error"] = "bad_reply"
        got, how = understand(before, base.get("text") or "", instruction, reason, lang, model)
        upd["how"] = how
        if got:
            upd["intention"], upd["why"] = got["intention"], got["why"] or None
            if got["general"]:
                upd["lid"] = _lesson(c, did, lang, fid, got, instruction, reason)
                learned += 1
        upd["updated_at"] = store.now()
        c.execute(f"UPDATE intents SET {', '.join(k + '=?' for k in upd)} WHERE fid=?", [*upd.values(), fid])
        c.commit()
    return {"revised": revised, "learned": learned}


def open_intent(c: sqlite3.Connection, fid: int, did: str, lang: str, instruction: str, reason: str) -> None:
    t = store.now()
    c.execute("""INSERT OR REPLACE INTO intents(fid, id, lang, instruction, reason, status, created_at, updated_at)
                 VALUES(?,?,?,?,?,'pending',?,?)""",
              (fid, did, lang, instruction[:MAX_IN] or None, reason[:MAX_IN] or None, t, t))
    c.commit()
