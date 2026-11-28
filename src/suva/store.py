"""SQLite store: decisions, triage scores, summaries, feedback, examples, labels, full-text search.

Single runtime database at var/suva.db (git-ignored).  It is rebuilt from
  data/<pool>/decisions/*.json   (crawled judgements; `suva db load`)
  judgements/                    (Suva's examples + Excel list)
  results/*.jsonl                (committed pipeline outputs; `suva db import`)
so judges can run the UI without re-running any LLM stage.

Decision id = file stem = bger docid without 'aza://', e.g. '09-07-2025-8C_178-2025'.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from . import config, examples

SCHEMA = """
CREATE TABLE IF NOT EXISTS decisions(
  id TEXT PRIMARY KEY, case_number TEXT, decision_date TEXT, published_date TEXT,
  chamber TEXT, subject_area TEXT, title TEXT, starred INTEGER DEFAULT 0, language TEXT, url TEXT,
  division TEXT, header TEXT, facts TEXT, considerations TEXT, dispositive TEXT, full_text TEXT,
  chars INTEGER, source TEXT DEFAULT 'crawl');
CREATE INDEX IF NOT EXISTS decisions_case ON decisions(case_number);
CREATE TABLE IF NOT EXISTS decision_pools(id TEXT, pool TEXT, PRIMARY KEY(id, pool));
CREATE TABLE IF NOT EXISTS triage(
  id TEXT PRIMARY KEY,
  score REAL,               -- final relevance 0..100 (what the UI sorts by)
  band TEXT,                -- 'high' | 'medium' | 'low'
  rule_score REAL, llm_score REAL,
  explanation_de TEXT, explanation_fr TEXT,   -- short human-readable why / why not
  signals TEXT,             -- JSON: list of {key,label_de,label_fr,weight,value} evidence chips
  model TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS summaries(
  id TEXT, lang TEXT,       -- lang 'de' | 'fr'
  title TEXT, text TEXT,
  status TEXT DEFAULT 'generated',  -- 'generated' | 'edited' | 'approved'
  model TEXT, meta TEXT,    -- JSON: few-shot example ids, verification report, ...
  created_at TEXT, updated_at TEXT, PRIMARY KEY(id, lang));
CREATE TABLE IF NOT EXISTS overrides(      -- expert's manual relevance decision
  id TEXT PRIMARY KEY, relevant INTEGER, score REAL, note TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS feedback(       -- append-only log the system learns from
  fid INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT, kind TEXT, payload TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS lessons(
  lid INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT,                -- 'terminology' | 'style' | 'structure' | 'intention'
  lang TEXT,                -- summary language it applies to: 'de' | 'fr' | 'both'
  rule_de TEXT, rule_fr TEXT,
  old TEXT, new TEXT,       -- the change it came from (removed / inserted words)
  term_old TEXT, term_new TEXT,   -- terminology only: replaced mechanically in new drafts
  status TEXT DEFAULT 'candidate',  -- 'candidate' | 'active' | 'dismissed' | 'retired'
  source_id TEXT, source_lang TEXT, source_fid INTEGER,
  seen INTEGER DEFAULT 1,   -- how many separate edits proposed the same lesson
  created_at TEXT, updated_at TEXT,
  why TEXT);                -- intention only: why the lawyer asked for it (their words, or what Apertus read)
CREATE TABLE IF NOT EXISTS lesson_scans(  -- summary_edit feedback rows already looked at
  fid INTEGER PRIMARY KEY, id TEXT, lessons INTEGER, how TEXT, scanned_at TEXT,
  changes TEXT);            -- JSON: every change of the edit, its kind and lesson (lid)
CREATE TABLE IF NOT EXISTS intents(       -- a save with an instruction or a reason (suva.summarize.intent)
  fid INTEGER PRIMARY KEY,  -- the summary_edit feedback row
  id TEXT, lang TEXT,
  instruction TEXT,         -- what the lawyer asked Apertus to do to the text ("make it more formal")
  reason TEXT,              -- why they changed it, in their words
  status TEXT,              -- 'pending' | 'done' | 'error'
  intention TEXT, why TEXT, -- what Apertus understood
  lid INTEGER,              -- the intention lesson proposed from it
  base TEXT, revised TEXT,  -- JSON {title, text}: the lawyer's text, and Apertus's revision of it
  revise_error TEXT,        -- why no revision was written ('llm_error', 'stale', 'bad_reply', 'unchanged')
  how TEXT,                 -- 'model' | 'rules'
  undone INTEGER DEFAULT 0, -- the lawyer went back to their own text
  created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS examples(
  case_number TEXT PRIMARY KEY, decision_id TEXT, title TEXT, text_de TEXT, text_fr TEXT,
  author TEXT, link TEXT, source_file TEXT);
CREATE TABLE IF NOT EXISTS relevance(       -- relevance pack (suva.relevance): rules + legal-point card + grounded judge
  id TEXT PRIMARY KEY,
  score REAL,               -- 100 x P(Suva picks it), held out for the labelled quarters
  band TEXT,                -- 'high' (on the list, >= 50) | 'medium' (on the list) | 'low'
  in_list INTEGER,          -- rule flag (UV/MV, or IV not dismissed) or score >= the model's cut-off
  area TEXT, outcome TEXT,  -- gate facts: 'UV/MV' | 'IV'; dismissed | upheld | partly_upheld | other
  verdict TEXT, own_legal_point INTEGER,      -- judge: new_aspect | departure | applied | different_issue
  court_action TEXT, standard_of_review TEXT, -- card: what the court did with the rule, and how far it reviewed
  legal_question TEXT, rule_stated TEXT, judge_reason TEXT,
  closest_pick TEXT, closest_pick_id TEXT,    -- the Suva pick whose reasoning is closest (passage matching)
  query_passage TEXT, anchor_passage TEXT,    -- consideration labels of the matched pair, e.g. 'E. 4.2'
  card TEXT, judge TEXT, evidence TEXT,       -- JSON: full card, full judge answer, top matches with both passages
  anchors TEXT,             -- which picks the matching / judge saw: 'before:<date>' (labelled quarters) or 'all'
  model TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS labels(
  raw TEXT PRIMARY KEY, case_number TEXT, quarter TEXT, created TEXT, decision_id TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS search_fts USING fts5(
  id UNINDEXED, case_number, title, body, tokenize='unicode61 remove_diacritics 2');
"""

RESULT_TABLES = ("triage", "summaries", "overrides", "feedback", "lessons", "lesson_scans", "intents", "relevance")
RELEVANCE_COLS = ("id", "score", "band", "in_list", "area", "outcome", "verdict", "own_legal_point", "court_action",
                  "standard_of_review", "legal_question", "rule_stated", "judge_reason", "closest_pick", "closest_pick_id",
                  "query_passage", "anchor_passage", "card", "judge", "evidence", "anchors", "model", "updated_at")


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = Path(path or config.DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path, timeout=120, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    c.execute("PRAGMA busy_timeout=120000")
    c.executescript(SCHEMA)
    _migrate(c)
    return c


def _migrate(c: sqlite3.Connection) -> None:
    """Columns added after a table was first created (CREATE TABLE IF NOT EXISTS leaves old tables as they are)."""
    for table, col, decl in (("lesson_scans", "changes", "TEXT"), ("lessons", "why", "TEXT"), ("relevance", "anchors", "TEXT")):
        if col not in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
            c.commit()


def rows(c: sqlite3.Connection, sql: str, args: Iterable[Any] = ()) -> list[dict]:
    return [dict(r) for r in c.execute(sql, tuple(args)).fetchall()]


def row(c: sqlite3.Connection, sql: str, args: Iterable[Any] = ()) -> dict | None:
    r = c.execute(sql, tuple(args)).fetchone()
    return dict(r) if r else None


# ---------------------------------------------------------------- ingestion
def decision_record(d: dict, source: str = "crawl") -> dict:
    """Flatten a data/<pool>/decisions/<id>.json document into a decisions row."""
    ix = d.get("index") or {}
    did = (d.get("docid") or ix.get("docid") or "").replace("aza://", "")
    return {
        "id": did, "case_number": d.get("case_number") or ix.get("case_number"),
        "decision_date": ix.get("decision_date"), "published_date": ix.get("published_date"),
        "chamber": ix.get("chamber"), "subject_area": ix.get("subject_area"),
        "title": ix.get("title") or d.get("subject"), "starred": int(bool(ix.get("starred"))),
        "language": d.get("language"), "url": d.get("url") or ix.get("url"), "division": d.get("division"),
        "header": d.get("header"), "facts": d.get("facts"), "considerations": d.get("considerations"),
        "dispositive": d.get("dispositive"), "full_text": d.get("full_text"),
        "chars": (d.get("meta") or {}).get("chars") or len(d.get("full_text") or ""), "source": source,
    }


def upsert_decision(c: sqlite3.Connection, rec: dict, pool: str | None = None) -> None:
    cols = list(rec)
    c.execute(f"INSERT OR REPLACE INTO decisions({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
              [rec[k] for k in cols])
    if pool:
        c.execute("INSERT OR IGNORE INTO decision_pools VALUES(?,?)", (rec["id"], pool))


def load_decisions(c: sqlite3.Connection, pools: Iterable[str] = config.POOLS, verbose: bool = True) -> None:
    for pool in pools:
        files = sorted((config.DATA_DIR / pool / "decisions").glob("*.json"))
        have = c.execute("SELECT count(*) FROM decision_pools WHERE pool=?", (pool,)).fetchone()[0]
        if files and have >= len(files):
            continue
        for f in files:
            upsert_decision(c, decision_record(json.loads(f.read_text(encoding="utf-8"))), pool)
        c.commit()
        if verbose:
            print(f"loaded {len(files)} decisions from {pool}", flush=True)


def load_examples_and_labels(c: sqlite3.Connection) -> None:
    def did(case: str | None) -> str | None:
        if not case:
            return None
        r = c.execute("SELECT id FROM decisions WHERE case_number=? ORDER BY decision_date", (case,)).fetchone()
        return r[0] if r else None

    for e in examples.load_examples():
        c.execute("INSERT OR REPLACE INTO examples VALUES(?,?,?,?,?,?,?,?)",
                  (e["case_number"], did(e["case_number"]), e["title"], e["text_de"], e["text_fr"],
                   e["author"], e["link"], e["source_file"]))
    months = {m: i + 1 for i, m in enumerate(("januar", "februar", "märz", "april", "mai", "juni", "juli", "august",
                                              "september", "oktober", "november", "dezember"))}

    def resolve(raw: str) -> str | None:
        """'BGer-Urteil 458/2025 vom 18. November 2025' (chamber prefix missing) -> '8C_458/2025' via the date."""
        m = re.search(r"\b(\d{1,4})/(\d{4}) vom (\d{1,2})\. (\w+) (\d{4})", raw)
        if not m or m.group(4).lower() not in months:
            return None
        date = f"{m.group(5)}-{months[m.group(4).lower()]:02d}-{int(m.group(3)):02d}"
        r = c.execute("SELECT case_number FROM decisions WHERE case_number LIKE ? ESCAPE '\\' AND decision_date=?",
                      (f"%\\_{m.group(1)}/{m.group(2)}", date)).fetchall()
        return r[0][0] if len(r) == 1 else None

    for l in examples.load_labels():
        case = l["case_number"] or (resolve(l["raw"]) if "BGer" in l["raw"] else None)
        c.execute("INSERT OR REPLACE INTO labels VALUES(?,?,?,?,?)",
                  (l["raw"], case, l["quarter"], l["created"], did(case)))
    c.commit()


def rebuild_fts(c: sqlite3.Connection) -> None:
    """Index judgement text plus any summaries (the searchable knowledge base)."""
    c.execute("DELETE FROM search_fts")
    c.execute("""INSERT INTO search_fts(id, case_number, title, body)
                 SELECT d.id, d.case_number, coalesce(d.title,''),
                        coalesce(d.full_text,'') || ' ' ||
                        coalesce((SELECT group_concat(s.text, ' ') FROM summaries s WHERE s.id=d.id), '')
                 FROM decisions d""")
    c.commit()


def init(pools: Iterable[str] = config.POOLS, verbose: bool = True) -> sqlite3.Connection:
    """Idempotent: create the DB, ingest decisions/examples/labels, import results/, build FTS."""
    c = connect()
    load_decisions(c, pools, verbose)
    load_examples_and_labels(c)
    if c.execute("SELECT count(*) FROM triage").fetchone()[0] == 0:
        import_results(c)
    if c.execute("SELECT count(*) FROM search_fts").fetchone()[0] == 0:
        rebuild_fts(c)
    return c


# ---------------------------------------------------------------- pipeline writes
def upsert_triage(c: sqlite3.Connection, id: str, *, score: float, band: str, rule_score: float | None = None,
                  llm_score: float | None = None, explanation_de: str = "", explanation_fr: str = "",
                  signals: list | None = None, model: str = "", commit: bool = True) -> None:
    c.execute("INSERT OR REPLACE INTO triage VALUES(?,?,?,?,?,?,?,?,?,?)",
              (id, score, band, rule_score, llm_score, explanation_de, explanation_fr,
               json.dumps(signals or [], ensure_ascii=False), model, now()))
    if commit:
        c.commit()


def upsert_relevance(c: sqlite3.Connection, row: dict, commit: bool = True) -> None:
    """One relevance-pack row; card / judge / evidence may be dicts or lists (stored as JSON)."""
    vals = {k: row.get(k) for k in RELEVANCE_COLS}
    for k in ("card", "judge", "evidence"):
        if not isinstance(vals[k], (str, type(None))):
            vals[k] = json.dumps(vals[k], ensure_ascii=False)
    vals["updated_at"] = vals["updated_at"] or now()
    c.execute(f"INSERT OR REPLACE INTO relevance({','.join(RELEVANCE_COLS)}) VALUES({','.join('?' * len(RELEVANCE_COLS))})",
              [vals[k] for k in RELEVANCE_COLS])
    if commit:
        c.commit()


def upsert_summary(c: sqlite3.Connection, id: str, lang: str, *, title: str, text: str, status: str = "generated",
                   model: str = "", meta: dict | None = None, commit: bool = True) -> None:
    old = c.execute("SELECT created_at FROM summaries WHERE id=? AND lang=?", (id, lang)).fetchone()
    t = now()
    c.execute("INSERT OR REPLACE INTO summaries VALUES(?,?,?,?,?,?,?,?,?)",
              (id, lang, title, text, status, model, json.dumps(meta or {}, ensure_ascii=False), old[0] if old else t, t))
    if commit:
        c.commit()


def add_feedback(c: sqlite3.Connection, id: str, kind: str, payload: dict) -> int:
    cur = c.execute("INSERT INTO feedback(id, kind, payload, created_at) VALUES(?,?,?,?)",
                    (id, kind, json.dumps(payload, ensure_ascii=False), now()))
    c.commit()
    return cur.lastrowid


# ---------------------------------------------------------------- results snapshot
def export_results(c: sqlite3.Connection, out: Path | None = None) -> None:
    out = Path(out or config.RESULTS_DIR)
    out.mkdir(parents=True, exist_ok=True)
    for t in RESULT_TABLES:
        with open(out / f"{t}.jsonl", "w", encoding="utf-8") as f:
            for r in rows(c, f"SELECT * FROM {t} ORDER BY 1, 2"):
                f.write(json.dumps(r, ensure_ascii=False) + "\n")


def import_results(c: sqlite3.Connection, src: Path | None = None) -> None:
    src = Path(src or config.RESULTS_DIR)
    for t in RESULT_TABLES:
        f = src / f"{t}.jsonl"
        if not f.exists():
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            cols = list(r)
            c.execute(f"INSERT OR REPLACE INTO {t}({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
                      [r[k] for k in cols])
    c.commit()
