"""FastAPI application: JSON API under /api, static UI from src/suva/web/."""
from __future__ import annotations

import io
import json
import re
import sqlite3
import threading
import time
import unicodedata
import zipfile
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .. import config, examples, game, store
from . import exports, original
from .jobs import Jobs, available

WEB_DIR = Path(__file__).resolve().parents[1] / "web"
DEFAULT_POOL = "q2-2026-decided"   # Suva groups its quarterly lists by decision date
POOL_ORDER = [DEFAULT_POOL, "q2-2026", "train"]
LANGS = ("de", "fr")

_tls = threading.local()


def db() -> sqlite3.Connection:
    """One connection per server thread (FastAPI runs sync endpoints in a thread pool)."""
    c = getattr(_tls, "c", None)
    if c is None or getattr(_tls, "path", None) != str(config.DB_PATH):
        c = store.connect()
        _tls.c, _tls.path = c, str(config.DB_PATH)
    return c


def _json(s: str | None, default: Any) -> Any:
    if not s:
        return default
    try:
        return json.loads(s)
    except (TypeError, ValueError):
        return default


def _fold(s: str) -> str:
    """Case- and accent-insensitive form for in-memory matching."""
    return "".join(ch for ch in unicodedata.normalize("NFKD", s.casefold()) if not unicodedata.combining(ch))


def reindex(c: sqlite3.Connection, ids: list[str]) -> None:
    """Refresh the knowledge-base index for some decisions (same rows as store.rebuild_fts)."""
    for did in ids:
        c.execute("DELETE FROM search_fts WHERE id=?", (did,))
        c.execute("""INSERT INTO search_fts(id, case_number, title, body)
                     SELECT d.id, d.case_number, coalesce(d.title,''),
                            coalesce(d.full_text,'') || ' ' ||
                            coalesce((SELECT group_concat(s.text, ' ') FROM summaries s WHERE s.id=d.id), '')
                     FROM decisions d WHERE d.id=?""", (did,))
    c.commit()


# ---------------------------------------------------------------- request bodies
class SummaryIn(BaseModel):
    title: str = ""
    text: str
    approve: bool = False
    base_updated_at: str | None = None
    instruction: str = Field("", max_length=1000)   # for Apertus to apply to the saved text ("more formal")
    reason: str = Field("", max_length=1000)        # why the lawyer changed it


class StatusIn(BaseModel):
    status: Literal["approved", "edited"]


class LessonFromChangeIn(BaseModel):
    fid: int
    n: int = Field(ge=1)


class LessonIn(BaseModel):
    status: Literal["candidate", "active", "dismissed", "retired"] | None = None
    lang: Literal["de", "fr", "both"] | None = None
    rule_de: str | None = Field(None, max_length=600)
    rule_fr: str | None = Field(None, max_length=600)


class OverrideIn(BaseModel):
    relevant: bool | None = None
    note: str = ""


class JobIn(BaseModel):
    kind: Literal["summarize", "score", "passages"] = "summarize"
    force: bool = False
    langs: list[Literal["de", "fr"]] = Field(default_factory=lambda: ["de", "fr"])


class BulkJobIn(JobIn):
    ids: list[str]


class ChatMsg(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=6000)


class ChatIn(BaseModel):
    messages: list[ChatMsg] = Field(min_length=1, max_length=40)
    decision_id: str | None = None
    lang: Literal["en", "de", "fr"] = "en"


class ListExportIn(BaseModel):
    ids: list[str]
    format: Literal["csv", "xlsx"] = "xlsx"
    lang: Literal["de", "fr"] = "de"
    name: str = "Urteile"


# ---------------------------------------------------------------- queries
LIST_SQL = """
SELECT d.id, d.case_number, d.decision_date, d.published_date, d.chamber, d.subject_area, d.title,
       d.language, d.starred, d.source, d.url,
       t.score, t.band, t.llm_score, t.rule_score, substr(t.explanation_de, 1, 400) AS explanation_de,
       substr(t.explanation_fr, 1, 400) AS explanation_fr,
       rl.score AS rel_score, rl.band AS rel_band, rl.in_list AS rel_in_list, rl.verdict AS rel_verdict,
       rl.court_action AS rel_court_action,
       o.relevant AS override, sde.status AS summary_de, sfr.status AS summary_fr,
       coalesce(sde.created_at, sfr.created_at) AS summary_created,
       (l.decision_id IS NOT NULL) AS labelled, (e.decision_id IS NOT NULL) AS example
FROM {src}
LEFT JOIN triage t ON t.id = d.id
LEFT JOIN relevance rl ON rl.id = d.id
LEFT JOIN overrides o ON o.id = d.id
LEFT JOIN summaries sde ON sde.id = d.id AND sde.lang = 'de'
LEFT JOIN summaries sfr ON sfr.id = d.id AND sfr.lang = 'fr'
LEFT JOIN (SELECT DISTINCT decision_id FROM labels WHERE decision_id IS NOT NULL) l ON l.decision_id = d.id
LEFT JOIN (SELECT DISTINCT decision_id FROM examples WHERE decision_id IS NOT NULL) e ON e.decision_id = d.id
{where}
"""


def list_items(c: sqlite3.Connection, pool: str | None = None, ids: list[str] | None = None) -> list[dict]:
    if ids is not None:
        marks = ",".join("?" * len(ids))
        sql = LIST_SQL.format(src="decisions d", where=f"WHERE d.id IN ({marks})")
        by_id = {r["id"]: r for r in store.rows(c, sql, ids)}
        return [by_id[i] for i in ids if i in by_id]
    if pool and pool != "all":
        sql = LIST_SQL.format(src="decision_pools p JOIN decisions d ON d.id = p.id", where="WHERE p.pool = ?")
        return store.rows(c, sql, (pool,))
    return store.rows(c, LIST_SQL.format(src="decisions d", where=""))


def ranked(items: list[dict]) -> list[dict]:
    """Score order with the triage stage's tie-break (suva.triage.core.rank_key): the unrounded model
    output (rule_score is monotone in the logit), newer decision first, case number.  Must give the
    same ranks as results/predictions_q2_2026.csv."""
    items = sorted(items, key=lambda r: r["case_number"] or "")
    items.sort(key=lambda r: r["decision_date"] or "", reverse=True)
    return sorted(items, key=lambda r: (r["score"] is None, -(r["score"] or 0), -(r["rule_score"] or 0)))


def relevance_meta(c: sqlite3.Connection) -> dict:
    """Which scoring methods have rows, plus the relevance pack's held-out headline (results/relevance_eval.json)."""
    n = c.execute("SELECT count(*) FROM relevance").fetchone()[0]
    ev = _json((config.RESULTS_DIR / "relevance_eval.json").read_text(encoding="utf-8")
               if (config.RESULTS_DIR / "relevance_eval.json").exists() else None, {})
    held = {q: {k: v.get("relevance", {}).get(k) for k in ("auc_uv", "top30", "list_f2")} | {"positives": v.get("positives")}
            for q, v in (ev.get("held_out") or {}).items()}
    return {"triage": True, "relevance": {"available": n > 0, "rows": n, "held_out": held, "q2": ev.get("q2")}}


def decision_or_404(c: sqlite3.Connection, did: str) -> dict:
    d = store.row(c, "SELECT * FROM decisions WHERE id=?", (did,))
    if not d:
        raise HTTPException(404, "decision not found")
    return d


def summaries_of(c: sqlite3.Connection, did: str) -> dict[str, dict]:
    out = {}
    for s in store.rows(c, "SELECT * FROM summaries WHERE id=?", (did,)):
        s["meta"] = _json(s.get("meta"), {})
        out[s["lang"]] = s
    return out


def data_version(c: sqlite3.Connection) -> str:
    r = c.execute("""SELECT (SELECT count(*) FROM triage), (SELECT max(updated_at) FROM triage),
                            (SELECT count(*) FROM relevance), (SELECT max(updated_at) FROM relevance),
                            (SELECT count(*) FROM summaries), (SELECT max(updated_at) FROM summaries),
                            (SELECT count(*) FROM overrides), (SELECT max(updated_at) FROM overrides),
                            (SELECT count(*) FROM decisions)""").fetchone()
    return "|".join(str(x) for x in r)


# ---------------------------------------------------------------- search helpers
_FTS_TOKEN = re.compile(r'"[^"]+"|\S+')


def fts_query(q: str) -> str:
    parts: list[str] = []
    for tok in _FTS_TOKEN.findall(q):
        if tok in ("OR", "AND", "NOT"):
            if parts and parts[-1] not in ("OR", "AND", "NOT"):
                parts.append(tok)
            continue
        prefix = tok.endswith("*")
        t = tok.strip('"').rstrip("*").replace('"', " ").strip()
        if t:
            parts.append(f'"{t}"' + ("*" if prefix else ""))
    while parts and parts[-1] in ("OR", "AND", "NOT"):
        parts.pop()
    return " ".join(parts)


def _terms(q: str) -> list[str]:
    out = []
    for tok in _FTS_TOKEN.findall(q):
        if tok in ("OR", "AND", "NOT"):
            continue
        t = tok.strip('"').rstrip("*").strip()
        if t:
            out.append(t)
    return out


def text_snippet(text: str, terms: list[str], width: int = 260) -> str | None:
    """Snippet around the first hit with \\x02..\\x03 marks; None unless every term occurs."""
    folded = _fold(text)
    fterms = [_fold(t) for t in terms]
    pos = [folded.find(t) for t in fterms]
    if not fterms or any(p < 0 for p in pos):
        return None
    start = max(0, min(pos) - width // 3)
    end = min(len(text), start + width)
    snip, fsnip = text[start:end], folded[start:end]
    # _fold keeps lengths for Latin text (decomposed accents are dropped), so offsets line up
    if len(fsnip) != len(snip):
        return ("…" if start else "") + snip + ("…" if end < len(text) else "")
    marks = []
    for t in fterms:
        i = fsnip.find(t)
        while i >= 0:
            marks.append((i, i + len(t)))
            i = fsnip.find(t, i + len(t))
    marks.sort()
    out, last = [], 0
    for a, b in marks:
        if a < last:
            continue
        out += [snip[last:a], "\x02", snip[a:b], "\x03"]
        last = b
    out.append(snip[last:])
    return ("…" if start else "") + "".join(out) + ("…" if end < len(text) else "")


# ---------------------------------------------------------------- the app
def create_app(job_workers: int = 2) -> FastAPI:
    app = FastAPI(title="Suva BGer review", docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
    # the chat answer streams as NDJSON: gzip would hold its small pieces back
    app.add_middleware(GZipMiddleware, minimum_size=2048,
                       exclude_content_types=("text/event-stream", "application/x-ndjson"))
    state: dict[str, Any] = {"fts_seen": None, "modules": None, "modules_at": 0.0}

    def job_done(job: dict) -> None:
        if job.get("status") == "done":
            c = store.connect()
            try:
                reindex(c, [job["decision_id"]])
            finally:
                c.close()

    jobs = Jobs(workers=job_workers, on_done=job_done)
    app.state.jobs = jobs

    def modules() -> dict:
        if state["modules"] is None or time.time() - state["modules_at"] > 30:
            # summaries need Apertus: without a key the buttons would only fail, so the UI hides them
            state["modules"] = {"score": available("score"),
                                "summarize": available("summarize") and bool(config.LLM_API_KEY)}
            state["modules_at"] = time.time()
        return state["modules"]

    def catch_up_fts(c: sqlite3.Connection) -> None:
        """Summaries written by the batch pipeline become searchable without a manual `suva db fts`."""
        last = state["fts_seen"]
        cur = c.execute("SELECT max(updated_at) FROM summaries").fetchone()[0]
        if cur and cur != last:
            ids = [r[0] for r in c.execute("SELECT DISTINCT id FROM summaries WHERE ? IS NULL OR updated_at > ?",
                                           (last, last))]
            reindex(c, ids)
        state["fts_seen"] = cur

    # ------------------------------------------------------------ pages
    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

    @app.middleware("http")
    async def no_store_static(request: Request, call_next):
        resp = await call_next(request)
        if request.url.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "no-cache"
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        return resp

    # ------------------------------------------------------------ overview
    @app.get("/api/meta")
    def meta() -> dict:
        c = db()
        catch_up_fts(c)
        pools = store.rows(c, """
            SELECT p.pool, count(*) AS n, count(t.id) AS scored,
                   count(DISTINCT s.id) AS summarised, count(DISTINCT a.id) AS approved,
                   sum(CASE WHEN o.id IS NOT NULL THEN 1 ELSE 0 END) AS overrides,
                   min(d.decision_date) AS decided_from, max(d.decision_date) AS decided_to,
                   min(nullif(d.published_date,'')) AS published_from, max(d.published_date) AS published_to
            FROM decision_pools p JOIN decisions d ON d.id = p.id
            LEFT JOIN triage t ON t.id = p.id LEFT JOIN overrides o ON o.id = p.id
            LEFT JOIN (SELECT DISTINCT id FROM summaries) s ON s.id = p.id
            LEFT JOIN (SELECT id FROM summaries GROUP BY id HAVING min(status = 'approved') = 1) a ON a.id = p.id
            GROUP BY p.pool""")
        pools.sort(key=lambda p: POOL_ORDER.index(p["pool"]) if p["pool"] in POOL_ORDER else 99)
        counts = {t: c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                  for t in ("decisions", "triage", "summaries", "overrides", "feedback", "examples", "labels")}
        counts["approved"] = c.execute("SELECT count(DISTINCT id) FROM summaries WHERE status='approved'").fetchone()[0]
        return {
            "pools": pools, "default_pool": DEFAULT_POOL, "counts": counts, "version": data_version(c),
            "llm": {"configured": bool(config.LLM_API_KEY), "model": config.LLM_NAME},
            "modules": modules(),
            "methods": relevance_meta(c),
            "jobs_active": sum(1 for j in jobs.list() if j["status"] in ("queued", "running")),
        }

    @app.get("/api/decisions")
    def decisions(pool: str = DEFAULT_POOL) -> JSONResponse:
        items = list_items(db(), pool)
        for r in items:
            r["labelled"], r["example"], r["starred"] = bool(r["labelled"]), bool(r["example"]), bool(r["starred"])
            r.pop("summary_created", None)
            r.pop("url", None)  # long; the decision view has it
        return JSONResponse({"pool": pool, "items": items, "version": data_version(db())})

    @app.get("/api/decisions/{did}")
    def decision(did: str) -> dict:
        c = db()
        d = decision_or_404(c, did)
        t = store.row(c, "SELECT * FROM triage WHERE id=?", (did,))
        if t:
            t["signals"] = _json(t.get("signals"), [])
        rel = store.row(c, "SELECT * FROM relevance WHERE id=?", (did,))
        if rel:
            for k, dflt in (("card", {}), ("judge", {}), ("evidence", [])):
                rel[k] = _json(rel.get(k), dflt)
        ex = store.row(c, "SELECT * FROM examples WHERE case_number=?", (d["case_number"],))
        if any(d.get(k) for k in ("facts", "considerations", "dispositive")):
            d["full_text"] = None  # the UI renders the sections; don't ship the text twice
        return {
            "decision": d,
            "pools": [r["pool"] for r in store.rows(c, "SELECT pool FROM decision_pools WHERE id=?", (did,))],
            "triage": t,
            "relevance": rel,
            "override": store.row(c, "SELECT * FROM overrides WHERE id=?", (did,)),
            "summaries": summaries_of(c, did),
            "example": ex,
            "labels": store.rows(c, "SELECT quarter, created FROM labels WHERE case_number=?", (d["case_number"],)),
            "feedback": [dict(f, payload=_json(f["payload"], {})) for f in store.rows(
                c, "SELECT fid, kind, payload, created_at FROM feedback WHERE id=? ORDER BY fid DESC LIMIT 40", (did,))],
            "jobs": jobs.list(did),
            "lessons": lesson_rows(c, "WHERE l.source_id=?", (did,)),
            "same_case": store.rows(c, "SELECT id, decision_date FROM decisions WHERE case_number=? AND id<>?",
                                    (d["case_number"], did)),
        }

    @app.get("/api/decisions/{did}/original")
    def decision_original(did: str) -> JSONResponse:
        """The ruling as bger.ch lays it out (see original.py); 404 when its page was never crawled."""
        decision_or_404(db(), did)
        paras = original.load(did)
        if not paras:
            raise HTTPException(404, "no original page for this decision")
        return JSONResponse({"paras": paras}, headers={"Cache-Control": "private, max-age=3600"})

    @app.get("/api/decisions/{did}/score-breakdown")
    def score_breakdown(did: str) -> dict:
        """How the score was computed (factor by factor, recomputed from the model) and the held-out track
        record of similar scores on Suva's labelled quarters."""
        c = db()
        decision_or_404(c, did)
        try:
            from ..triage import core as triage
        except ImportError:
            return {"available": False, "reason": "no_model", "track_record": None}
        ver = data_version(c)
        if state.get("track_ver") != ver:
            state["track"], state["track_ver"] = triage.track_record(c), ver
        return {**triage.breakdown(c, did), "track_record": state["track"]}

    # ------------------------------------------------------------ lawyer's edits (all logged to feedback)
    @app.put("/api/decisions/{did}/summaries/{lang}")
    def save_summary(did: str, lang: Literal["de", "fr"], body: SummaryIn) -> dict:
        c = db()
        d = decision_or_404(c, did)
        old = summaries_of(c, did).get(lang)
        if old and body.base_updated_at and old["updated_at"] != body.base_updated_at:
            raise HTTPException(409, "summary changed since it was loaded")
        meta = dict(old["meta"]) if old else {}
        if old and old["status"] == "generated" and "ai_draft" not in meta:
            meta["ai_draft"] = {"title": old["title"], "text": old["text"], "model": old.get("model"),
                                "created_at": old.get("updated_at")}
        instruction, reason = body.instruction.strip(), body.reason.strip()
        status = "approved" if body.approve and not instruction else "edited"   # Apertus's revision is still to read
        # the stored checks describe the old text: check the lawyer's text again (deterministic, no LLM)
        try:
            from ..summarize.pipeline import recheck
            meta = recheck(c, did, lang, body.text.strip(), meta)
        except ImportError:
            meta = {k: v for k, v in meta.items() if k not in ("checks", "verification")}
        store.upsert_summary(c, did, lang, title=body.title.strip(), text=body.text.strip(), status=status,
                             model=(old or {}).get("model") or "", meta=meta)
        fid = store.add_feedback(c, did, "summary_edit", {
            "lang": lang, "status": status,
            "before": {"title": old["title"], "text": old["text"], "status": old["status"]} if old else None,
            "after": {"title": body.title.strip(), "text": body.text.strip()},
            **({"instruction": instruction} if instruction else {}), **({"reason": reason} if reason else {}),
        })
        if status == "approved":
            store.add_feedback(c, did, "summary_approve", {"lang": lang})
        reindex(c, [did])
        out = summaries_of(c, did)[lang]
        # with Apertus connected, check the sentences the lawyer wrote against the judgement, in the background
        if modules()["summarize"]:
            out["passage_job"] = jobs.submit("passages", did, store.row(c, "SELECT case_number FROM decisions "
                                                                           "WHERE id=?", (did,))["case_number"],
                                             langs=[lang])
        changed = bool(old) and old["text"].strip() != body.text.strip()
        if changed:   # look for lessons in the edit (background)
            out["lessons_job"] = jobs.submit("lessons", did, d["case_number"])
        out["edit_fid"] = fid
        # what the lawyer meant: with Apertus also read from the edit alone, without it only from their words
        if old and (instruction or reason or (changed and modules()["summarize"])):
            from ..summarize import intent
            intent.open_intent(c, fid, did, lang, instruction, reason)
            out["intent_job"] = jobs.submit("intent", did, d["case_number"])
        return out

    @app.post("/api/decisions/{did}/summaries/{lang}/status")
    def set_status(did: str, lang: Literal["de", "fr"], body: StatusIn) -> dict:
        c = db()
        s = summaries_of(c, did).get(lang)
        if not s:
            raise HTTPException(404, "no summary")
        c.execute("UPDATE summaries SET status=?, updated_at=? WHERE id=? AND lang=?",
                  (body.status, store.now(), did, lang))
        c.commit()
        store.add_feedback(c, did, "summary_approve" if body.status == "approved" else "summary_reopen",
                           {"lang": lang, "title": s["title"], "text": s["text"], "previous": s["status"]})
        return summaries_of(c, did)[lang]

    @app.put("/api/decisions/{did}/override")
    def set_override(did: str, body: OverrideIn) -> dict:
        c = db()
        decision_or_404(c, did)
        t = store.row(c, "SELECT score, band FROM triage WHERE id=?", (did,)) or {}
        if body.relevant is None:
            c.execute("DELETE FROM overrides WHERE id=?", (did,))
        else:
            # score stays NULL: the lawyer gives a verdict, not a number; on re-scoring the triage
            # pins relevant -> >= 90 and not relevant -> <= 5, and uses the verdict as a training label
            c.execute("INSERT OR REPLACE INTO overrides VALUES(?,?,?,?,?)",
                      (did, int(body.relevant), None, body.note.strip(), store.now()))
        c.commit()
        store.add_feedback(c, did, "override", {"relevant": body.relevant, "note": body.note.strip(),
                                                "model_score": t.get("score"), "model_band": t.get("band")})
        return {"override": store.row(c, "SELECT * FROM overrides WHERE id=?", (did,))}

    # ------------------------------------------------------------ background jobs
    @app.post("/api/decisions/{did}/jobs")
    def start_job(did: str, body: JobIn) -> dict:
        d = decision_or_404(db(), did)
        return jobs.submit(body.kind, did, d["case_number"], force=body.force, langs=list(body.langs))

    @app.post("/api/jobs")
    def start_jobs(body: BulkJobIn) -> list[dict]:
        c = db()
        out = []
        for did in body.ids[:200]:
            d = store.row(c, "SELECT case_number FROM decisions WHERE id=?", (did,))
            if d:
                out.append(jobs.submit(body.kind, did, d["case_number"], force=body.force, langs=list(body.langs)))
        return out

    @app.get("/api/jobs")
    def list_jobs(decision_id: str | None = None) -> list[dict]:
        return jobs.list(decision_id)

    # ------------------------------------------------------------ knowledge base
    @app.get("/api/search")
    def search(q: str = Query(..., min_length=1), pool: str = "all", limit: int = 60) -> dict:
        c = db()
        terms = _terms(q)
        limit = max(1, min(limit, 200))
        out: dict[str, Any] = {"q": q, "judgements": [], "total": 0, "summaries": [], "examples": []}
        # 1) exact case number
        case = examples.norm_case(q.replace(" ", "_")) if re.search(r"\d+[A-Z][ _]\d+/\d{4}", q) else None
        exact = [r["id"] for r in store.rows(c, "SELECT id FROM decisions WHERE case_number=?", (case,))] if case else []
        # 2) judgements (full-text index)
        fq = fts_query(q)
        pool_sql, args = "", [fq]
        if pool != "all":
            pool_sql, args = " AND f.id IN (SELECT id FROM decision_pools WHERE pool=?)", [fq, pool]
        hits: list[tuple[str, str]] = []
        if fq:
            try:
                out["total"] = c.execute(f"SELECT count(*) FROM search_fts f WHERE search_fts MATCH ?{pool_sql}",
                                         args).fetchone()[0]
                hits = [(r[0], r[1]) for r in c.execute(
                    f"""SELECT f.id, snippet(search_fts, 3, char(2), char(3), '…', 28)
                        FROM search_fts f WHERE search_fts MATCH ?{pool_sql}
                        ORDER BY bm25(search_fts, 0.0, 10.0, 4.0, 1.0) LIMIT ?""", [*args, limit]).fetchall()]
            except sqlite3.OperationalError as e:
                out["error"] = str(e)
        snippets = dict(hits)
        ids = list(dict.fromkeys(exact + [h for h, _ in hits]))
        items = list_items(c, ids=ids)
        for it in items:
            it["snippet"] = snippets.get(it["id"], "")
            it["exact"] = it["id"] in exact
        out["judgements"] = items
        # 3) generated / edited summaries and 4) Suva's own example summaries
        if terms:
            for s in store.rows(c, """SELECT s.id, s.lang, s.title, s.text, s.status, d.case_number, d.decision_date
                                      FROM summaries s JOIN decisions d ON d.id = s.id"""):
                snip = text_snippet(f"{s['title']}\n{s['text']}", terms)
                if snip:
                    out["summaries"].append({k: s[k] for k in ("id", "lang", "title", "status", "case_number",
                                                              "decision_date")} | {"snippet": snip})
            for e in store.rows(c, "SELECT * FROM examples"):
                for lang in LANGS:
                    snip = text_snippet(f"{e['title']}\n{e['text_' + lang]}", terms)
                    if snip:
                        out["examples"].append({"case_number": e["case_number"], "decision_id": e["decision_id"],
                                                "title": e["title"], "lang": lang, "author": e["author"],
                                                "snippet": snip})
                        break
        return out

    # ------------------------------------------------------------ validation on Suva's labelled quarters
    @app.get("/api/validation")
    def validation(pool: str = "train") -> dict:
        """Per labelled quarter: rank the pool's decisions decided in that quarter by score and count
        how many of Suva's listed decisions are in our top 30 / top 50 (the challenge's hit score)."""
        c = db()
        items = list_items(c, pool)
        lab_rows = store.rows(c, "SELECT raw, decision_id, case_number, quarter FROM labels")
        out = []
        for q in sorted({r["quarter"] for r in lab_rows if r["quarter"]}):
            cand = ranked([r for r in items if exports.quarter(r["decision_date"]) == q])
            rank = {r["id"]: i + 1 for i, r in enumerate(cand) if r["score"] is not None}
            by_id = {r["id"]: r for r in cand}
            listed = {r["decision_id"] for r in lab_rows if r["quarter"] == q and r["decision_id"]}

            def entry(r: dict) -> dict:
                return {k: r[k] for k in ("id", "case_number", "title", "score", "band", "override", "decision_date",
                                          "chamber", "language")} | {"rank": rank.get(r["id"]),
                                                                    "listed": r["id"] in listed}

            labelled = sorted((entry(by_id[i]) for i in listed if i in by_id),
                              key=lambda e: (e["rank"] is None, e["rank"] or 0))
            ranks = sorted(e["rank"] for e in labelled if e["rank"])
            curve_max = min(len(cand), 300)
            curve, j = [], 0
            for k in range(1, curve_max + 1):
                while j < len(ranks) and ranks[j] <= k:
                    j += 1
                curve.append(j)
            out.append({
                "quarter": q, "candidates": len(cand), "scored": len(rank), "listed": len(labelled),
                "at_k": [{"k": k, "hits": sum(1 for x in ranks if x <= k)} for k in (10, 30, 50, 100)],
                "labelled": labelled,
                "top": [entry(r) for r in cand[:50] if r["score"] is not None],
                "not_in_pool": [r["raw"] for r in lab_rows if r["quarter"] == q
                                and (not r["decision_id"] or r["decision_id"] not in by_id)],
                "curve": curve,
            })
        return {"pool": pool, "quarters": out}

    # ------------------------------------------------------------ Lawyer or Apertus? (the guessing game)
    @app.get("/api/game")
    def game_rounds() -> dict:
        """Rulings with Suva's brief and the held-out Apertus brief (results/game_rounds.json)."""
        c = db()
        rounds = []
        for r in game.load():
            d = store.row(c, "SELECT id, title, decision_date FROM decisions WHERE case_number=? "
                             "ORDER BY decision_date DESC LIMIT 1", (r["case_number"],)) or {}
            rounds.append(r | {"id": d.get("id"), "title": d.get("title"), "decision_date": d.get("decision_date")})
        return {"rounds": rounds}

    # ------------------------------------------------------------ Ask Apertus (questions about the rulings)
    @app.post("/api/chat")
    def ask(body: ChatIn) -> StreamingResponse:
        """Streams NDJSON: {"type":"meta",...search stats}, {"type":"delta","text":...}*, then
        {"type":"done","answer":...,"cites":[...]} or {"type":"error","detail":...}."""
        from .. import llm
        from . import chat
        c = db()
        if body.decision_id:
            decision_or_404(c, body.decision_id)
        try:
            msgs, known, stats = chat.prepare(c, [m.model_dump() for m in body.messages], body.decision_id, body.lang)
        except ValueError as e:
            raise HTTPException(422, str(e))
        except llm.LLMError as e:
            raise HTTPException(502, f"llm_error: {e}")

        canned = stats.pop("canned", None)

        def lines():
            yield json.dumps({"type": "meta", **stats}, ensure_ascii=False) + "\n"
            if canned:  # a plain greeting: a fixed reply, no answering call
                yield json.dumps({"type": "delta", "text": canned}, ensure_ascii=False) + "\n"
                yield json.dumps({"type": "done", "answer": canned, "cites": []}, ensure_ascii=False) + "\n"
                return
            parts: list[str] = []
            try:
                for piece in llm.chat_stream(msgs, **chat.ANSWER_KW):
                    parts.append(piece)
                    yield json.dumps({"type": "delta", "text": piece}, ensure_ascii=False) + "\n"
            except llm.LLMError as e:
                yield json.dumps({"type": "error", "detail": f"llm_error: {e}"}) + "\n"
                return
            text = "".join(parts).strip()
            yield json.dumps({"type": "done", "answer": text, "cites": chat.cites_in(db(), text, known)},
                             ensure_ascii=False) + "\n"

        return StreamingResponse(lines(), media_type="application/x-ndjson",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    # ------------------------------------------------------------ lessons from the lawyers' edits
    def lesson_rows(c: sqlite3.Connection, where: str = "", args: tuple = ()) -> list[dict]:
        rows = store.rows(c, f"""SELECT l.*, d.case_number FROM lessons l LEFT JOIN decisions d ON d.id = l.source_id
                                 {where} ORDER BY l.lid DESC""", args)
        if rows:
            from ..summarize import lessons as L
            used = L.usage(c)
            for r in rows:
                r["used"] = used.get(r["lid"], 0)
        return rows

    def edit_labels(c: sqlite3.Connection, fid: int, before: str, after: str) -> tuple[list[dict], dict | None]:
        """Each change of an edit with its kind and lesson id: stored by the scan; for an edit scanned before
        changes were stored, rebuilt and matched to its lessons by the words changed."""
        from ..summarize import lessons as L
        scan = store.row(c, "SELECT * FROM lesson_scans WHERE fid=?", (fid,))
        labels = _json(scan.get("changes") if scan else None, None)
        if labels is None:
            labels = [{"n": i, "old": ch["old"], "new": ch["new"], "kind": "unchecked"}
                      for i, ch in enumerate(L.changes(before, after), 1)]
            for les in store.rows(c, "SELECT lid, kind, old, new FROM lessons WHERE source_fid=?", (fid,)):
                for lb in labels:
                    if "lid" not in lb and lb["old"] == les["old"] and lb["new"] == les["new"]:
                        lb["lid"], lb["kind"] = les["lid"], les["kind"]
                        break
        return labels, scan

    @app.get("/api/decisions/{did}/review")
    def edit_review(did: str, lang: Literal["de", "fr"] = "de", fid: int | None = None) -> dict:
        """One summary edit for the review page: the text with numbered changes, what each change is, and the
        lessons proposed from it. Without fid: the latest edit of `lang` that still has lessons to decide, else
        the latest edit."""
        from ..summarize import lessons as L
        c = db()
        d = decision_or_404(c, did)
        if fid is None:
            r = store.row(c, """SELECT f.fid FROM feedback f WHERE f.id=? AND f.kind='summary_edit'
                                AND json_extract(f.payload, '$.lang')=? AND EXISTS (SELECT 1 FROM lessons l
                                WHERE l.source_fid=f.fid AND l.status='candidate') ORDER BY f.fid DESC LIMIT 1""",
                          (did, lang)) or store.row(c, """SELECT fid FROM feedback WHERE id=? AND kind='summary_edit'
                                AND json_extract(payload, '$.lang')=? ORDER BY fid DESC LIMIT 1""", (did, lang))
            if not r:
                raise HTTPException(404, "no edit of this summary")
            fid = r["fid"]
        f = store.row(c, "SELECT * FROM feedback WHERE fid=? AND id=? AND kind='summary_edit'", (fid, did))
        if not f:
            raise HTTPException(404, "edit not found")
        p = _json(f["payload"], {})
        before, after = ((p.get("before") or {}).get("text") or ""), ((p.get("after") or {}).get("text") or "")
        labels, scan = edit_labels(c, fid, before, after)
        lids = [lb["lid"] for lb in labels if lb.get("lid")]
        les = lesson_rows(c, f"WHERE l.lid IN ({','.join('?' * len(lids))})", tuple(lids)) if lids else []
        return {"id": did, "case_number": d["case_number"], "lang": p.get("lang") or lang, "fid": fid,
                "saved_at": f["created_at"], "status": p.get("status"),
                "segments": L.segments(before, after), "changes": labels, "lessons": les,
                "pending": scan is None, "how": scan["how"] if scan else None}

    @app.post("/api/lessons")
    def lesson_from_change(body: LessonFromChangeIn) -> dict:
        """The lawyer turns a change the scan kept to the ruling into a lesson (a candidate, to be worded)."""
        from ..summarize import lessons as L
        c = db()
        f = store.row(c, "SELECT * FROM feedback WHERE fid=? AND kind='summary_edit'", (body.fid,))
        if not f:
            raise HTTPException(404, "edit not found")
        p = _json(f["payload"], {})
        lang = p.get("lang") if p.get("lang") in LANGS else "de"
        labels, scan = edit_labels(c, body.fid, (p.get("before") or {}).get("text") or "", (p.get("after") or {}).get("text") or "")
        if body.n > len(labels):
            raise HTTPException(404, "change not found")
        lb = labels[body.n - 1]
        if lb.get("lid"):
            return lesson_rows(c, "WHERE l.lid=?", (lb["lid"],))[0]
        lid = L.add(c, {**L.manual(lb, lang), "old": lb["old"], "new": lb["new"]}, f["id"], lang, body.fid)
        lb["lid"] = lid
        c.execute("INSERT OR REPLACE INTO lesson_scans(fid, id, lessons, how, scanned_at, changes) VALUES(?,?,?,?,?,?)",
                  (body.fid, f["id"], sum(1 for x in labels if x.get("lid")), scan["how"] if scan else "manual",
                   store.now(), json.dumps(labels, ensure_ascii=False)))
        c.commit()
        store.add_feedback(c, f["id"], "lesson_manual", {"lid": lid, "lang": lang, "now": {"old": lb["old"], "new": lb["new"]}})
        return lesson_rows(c, "WHERE l.lid=?", (lid,))[0]

    def intent_out(c: sqlite3.Connection, it: dict) -> dict:
        out = {**it, "base": _json(it.get("base"), None), "revised": _json(it.get("revised"), None),
               "undone": bool(it.get("undone"))}
        out["lesson"] = lesson_rows(c, "WHERE l.lid=?", (it["lid"],))[0] if it.get("lid") else None
        cur = summaries_of(c, it["id"]).get(it["lang"])
        # the revision can be undone while the summary still is Apertus's revision
        out["can_undo"] = bool(out["revised"] and not out["undone"] and cur
                               and cur["text"].strip() == out["revised"]["text"].strip())
        return out

    @app.get("/api/edits/{fid}/intent")
    def edit_intent(fid: int) -> dict:
        """What Apertus understood from a save: the intention, the why, its revision, the lesson proposed."""
        c = db()
        it = store.row(c, "SELECT * FROM intents WHERE fid=?", (fid,))
        if not it:
            raise HTTPException(404, "no intent for this edit")
        return intent_out(c, it)

    @app.post("/api/edits/{fid}/intent/undo")
    def edit_intent_undo(fid: int) -> dict:
        """Back to the text the lawyer saved, before Apertus applied their instruction."""
        c = db()
        it = store.row(c, "SELECT * FROM intents WHERE fid=?", (fid,))
        if not it:
            raise HTTPException(404, "no intent for this edit")
        o = intent_out(c, it)
        if not o["can_undo"]:
            raise HTTPException(409, "the summary is no longer Apertus's revision")
        cur = summaries_of(c, it["id"])[it["lang"]]
        meta = dict(cur["meta"])
        try:
            from ..summarize.pipeline import recheck
            meta = recheck(c, it["id"], it["lang"], o["base"]["text"], meta)
        except ImportError:
            meta = {k: v for k, v in meta.items() if k not in ("checks", "verification")}
        store.upsert_summary(c, it["id"], it["lang"], title=o["base"].get("title") or "", text=o["base"]["text"],
                             status="edited", model=cur.get("model") or "", meta=meta)
        c.execute("UPDATE intents SET undone=1, updated_at=? WHERE fid=?", (store.now(), fid))
        c.commit()
        store.add_feedback(c, it["id"], "summary_revise_undo", {"lang": it["lang"], "fid": fid})
        reindex(c, [it["id"]])
        return {**intent_out(c, store.row(c, "SELECT * FROM intents WHERE fid=?", (fid,))),
                "summary": summaries_of(c, it["id"])[it["lang"]]}

    @app.get("/api/lessons")
    def lessons_list() -> dict:
        c = db()
        items = lesson_rows(c)
        counts = {k: 0 for k in ("candidate", "active", "dismissed", "retired")}
        for r in items:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        return {"items": items, "counts": counts}

    @app.patch("/api/lessons/{lid}")
    def lesson_update(lid: int, body: LessonIn) -> dict:
        c = db()
        cur = store.row(c, "SELECT * FROM lessons WHERE lid=?", (lid,))
        if not cur:
            raise HTTPException(404, "lesson not found")
        upd = {k: v.strip() if isinstance(v, str) else v for k, v in body.model_dump(exclude_none=True).items()}
        if "rule_de" in upd and not upd["rule_de"] or "rule_fr" in upd and not upd["rule_fr"]:
            raise HTTPException(422, "a rule cannot be empty")
        if upd:
            sets = ", ".join(f"{k}=?" for k in upd)
            c.execute(f"UPDATE lessons SET {sets}, updated_at=? WHERE lid=?", [*upd.values(), store.now(), lid])
            c.commit()
            kind = {"active": "lesson_confirm", "dismissed": "lesson_dismiss", "retired": "lesson_retire",
                    "candidate": "lesson_reopen"}.get(upd.get("status"), "lesson_edit")
            store.add_feedback(c, cur["source_id"], kind, {"lid": lid, "lang": upd.get("lang", cur["lang"]),
                                                           "previous": {k: cur[k] for k in upd}, "now": upd})
        return lesson_rows(c, "WHERE l.lid=?", (lid,))[0]

    # ------------------------------------------------------------ learning log
    @app.get("/api/feedback")
    def feedback(limit: int = 200) -> dict:
        c = db()
        rows = store.rows(c, """SELECT f.fid, f.id, f.kind, f.payload, f.created_at, d.case_number
                                FROM feedback f LEFT JOIN decisions d ON d.id = f.id
                                ORDER BY f.fid DESC LIMIT ?""", (max(1, min(limit, 1000)),))
        for r in rows:
            r["payload"] = _json(r["payload"], {})
        kinds = dict(c.execute("SELECT kind, count(*) FROM feedback GROUP BY kind").fetchall())
        learn = {
            "expert_summaries": c.execute("SELECT count(DISTINCT id) FROM summaries "
                                          "WHERE status IN ('edited','approved')").fetchone()[0],
            "overrides": c.execute("SELECT count(*) FROM overrides WHERE relevant IS NOT NULL").fetchone()[0],
            "lessons": c.execute("SELECT count(*) FROM lessons WHERE status='active'").fetchone()[0],
        }
        return {"items": rows, "kinds": kinds, "learn": learn}

    # ------------------------------------------------------------ exports
    def _attachment(data: bytes, name: str, media: str) -> Response:
        return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})

    def _list_file(items: list[dict], fmt: str, lang: str, name: str) -> Response:
        rows = exports.list_rows(items, lang)
        stamp = time.strftime("%Y-%m-%d")
        base = re.sub(r"[^0-9A-Za-z_-]+", "_", name).strip("_") or "Urteile"
        if fmt == "csv":
            return _attachment(exports.to_csv(rows), f"{base}_{stamp}.csv", "text/csv; charset=utf-8")
        return _attachment(exports.to_xlsx(rows), f"{base}_{stamp}.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    @app.get("/api/export/list.{fmt}")
    def export_list(fmt: Literal["csv", "xlsx"], pool: str = DEFAULT_POOL, top: int | None = None,
                    min_score: float | None = None, lang: Literal["de", "fr"] = "de") -> Response:
        items = ranked(list_items(db(), pool))
        if min_score is not None:
            items = [r for r in items if (r["score"] or 0) >= min_score]
        if top:
            items = items[:top]
        return _list_file(items, fmt, lang, f"BG_Urteile_{pool}")

    @app.post("/api/export/list")
    def export_selection(body: ListExportIn) -> Response:
        return _list_file(list_items(db(), ids=body.ids[:20000]), body.format, body.lang, body.name)

    def _summary_export(c: sqlite3.Connection, did: str, author: str) -> tuple[str, str]:
        d = decision_or_404(c, did)
        sums = summaries_of(c, did)
        if not sums:
            raise HTTPException(404, "no summary yet")
        return exports.export_filename(d["case_number"] or did, "html"), exports.summary_html(d, sums, author)

    @app.get("/api/export/summary/{did}.html")
    def export_summary(did: str, author: str = "", inline: bool = False) -> Response:
        name, page = _summary_export(db(), did, author)
        if inline:
            return HTMLResponse(page)
        return _attachment(page.encode("utf-8"), name, "text/html; charset=utf-8")

    @app.get("/api/export/summaries.zip")
    def export_summaries(pool: str = "all", status: Literal["approved", "any"] = "approved",
                         author: str = "") -> Response:
        c = db()
        where = "WHERE s.status='approved'" if status == "approved" else ""
        ids = [r[0] for r in c.execute(f"SELECT DISTINCT s.id FROM summaries s {where}")]
        if pool != "all":
            in_pool = {r[0] for r in c.execute("SELECT id FROM decision_pools WHERE pool=?", (pool,))}
            ids = [i for i in ids if i in in_pool]
        if not ids:
            raise HTTPException(404, "no summaries to export")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for did in ids:
                name, page = _summary_export(c, did, author)
                z.writestr(name, page)
        return _attachment(buf.getvalue(), f"Zusammenfassungen_{time.strftime('%Y-%m-%d')}.zip", "application/zip")

    @app.exception_handler(sqlite3.OperationalError)
    async def db_busy(_request: Request, exc: sqlite3.OperationalError):
        return JSONResponse({"detail": f"database: {exc}"}, status_code=503)

    return app

