"""End-to-end run (`suva run`): DB -> triage -> relevance pack -> top-N summaries -> results/ snapshot -> where the UI is.

    suva run                                   # q2-2026-decided, top 10, needs LLM_API_KEY
    suva run --pool q2-2026 --top 30
    suva run --offline                         # no LLM: build the DB from data/ + the committed results/
    suva run --serve --port 8080               # ... and start the review UI at the end
    suva run --offline --serve --host 0.0.0.0 --export-every 10   # cloud replica with ephemeral var/

Each stage is called through its own entry point (`suva triage`, `suva summarize`), so this module
holds no pipeline logic of its own.  Every step is resumable: the DB build skips loaded pools, triage
rewrites only rows whose model signature changed (Apertus readings come from var/llm_cache.db), and
summarisation skips decisions that already have both language versions.  Re-running after an
interruption therefore continues where it stopped.

Without LLM_API_KEY the run switches to --offline by itself: the UI then shows the committed
snapshot (scores, explanations, summaries) and needs no network at all.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import time

from . import config, llm, store

DEFAULT_POOL = "q2-2026-decided"
DEFAULT_TOP = 10


def _step(n: int, title: str) -> float:
    print(f"\n== [{n}/4] {title}", flush=True)
    return time.time()


def _done(t: float) -> None:
    print(f"   ({time.time() - t:.0f}s)", flush=True)


def check_llm() -> str | None:
    """One tiny uncached request so a wrong key / URL fails in seconds, not after the triage stage.
    Returns an error message, or None when the endpoint answers."""
    try:
        llm.chat([{"role": "user", "content": "Antworte nur mit: OK"}], max_tokens=8, cache=False, retries=2)
        return None
    except llm.LLMError as e:
        return str(e)


def top_rows(c, pool: str, n: int) -> list[dict]:
    """The N best-scored decisions of a pool with their summary status (same order as the UI)."""
    return store.rows(c, """
        SELECT d.id, d.case_number, d.decision_date, t.score, t.band,
               (SELECT group_concat(s.lang || ':' || s.status, ' ') FROM summaries s WHERE s.id = d.id) AS summaries
        FROM decision_pools p JOIN decisions d ON d.id = p.id JOIN triage t ON t.id = d.id
        LEFT JOIN overrides o ON o.id = d.id
        WHERE p.pool = ? AND coalesce(o.relevant, 1) != 0
        ORDER BY coalesce(o.score, t.score) DESC, d.decision_date DESC, d.case_number LIMIT ?""", (pool, n))


def report(c, pool: str, n: int) -> None:
    counts = store.row(c, """SELECT count(*) AS n, count(t.id) AS scored,
                                    count(DISTINCT s.id) AS summarised
                             FROM decision_pools p LEFT JOIN triage t ON t.id = p.id
                             LEFT JOIN (SELECT DISTINCT id FROM summaries) s ON s.id = p.id
                             WHERE p.pool = ?""", (pool,)) or {}
    print(f"\npool {pool}: {counts.get('n', 0)} decisions, {counts.get('scored', 0)} scored, "
          f"{counts.get('summarised', 0)} summarised")
    rows = top_rows(c, pool, n)
    if rows:
        print(f"top {len(rows)}:")
        for k, r in enumerate(rows, 1):
            print(f"  {k:3d}. {r['case_number']:14s} {r['decision_date'] or '':10s} score {r['score']:5.1f} "
                  f"{r['band']:6s} {r['summaries'] or 'no summary yet'}")


def _state(c) -> tuple:
    return tuple(c.execute(f"SELECT count(*), max({col}) FROM {t}").fetchone()
                 for t, col in (("triage", "updated_at"), ("summaries", "updated_at"),
                                ("overrides", "updated_at"), ("feedback", "fid")))


def export_if_changed(last: tuple | None) -> tuple:
    """Write results/ when the review state changed since `last`; never from a DB without triage rows,
    so a replica that started before its snapshot was in place cannot overwrite that snapshot."""
    c = store.connect()
    try:
        s = _state(c)
        if s != last and s[0][0] > 0:
            store.export_results(c)
            print(f"[export] results/ written ({s[1][0]} summaries, {s[2][0]} overrides, {s[3][0]} feedback)",
                  flush=True)
        return s
    finally:
        c.close()


def start_exporter(minutes: float) -> None:
    """Background snapshot of the lawyers' work for hosts whose var/ is ephemeral (e.g. Azure Container
    Apps EmptyDir): results/ sits on durable storage, and store.init() re-imports it on a fresh start."""
    import threading

    c = store.connect()
    last = _state(c)
    c.close()

    def loop():
        nonlocal last
        while True:
            time.sleep(minutes * 60)
            try:
                last = export_if_changed(last)
            except Exception as e:  # noqa: BLE001 - keep serving; try again next round
                print(f"[export] failed: {e}", file=sys.stderr, flush=True)

    threading.Thread(target=loop, name="suva-export", daemon=True).start()
    print(f"[export] results/ snapshot every {minutes:g} min when something changed", flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="suva run", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pool", default=DEFAULT_POOL, choices=[p for p in config.POOLS if p != "train"],
                    help=f"pool to triage and summarise (default {DEFAULT_POOL})")
    ap.add_argument("--top", type=int, default=DEFAULT_TOP, help=f"summarise the N best-scored (default {DEFAULT_TOP})")
    ap.add_argument("--offline", action="store_true",
                    help="no batch LLM stages: DB + committed results/ snapshot only (automatic without "
                         "LLM_API_KEY); with --serve, the UI's own jobs still use the LLM when a key is set")
    ap.add_argument("--skip-triage", action="store_true", help="keep the stored triage scores")
    ap.add_argument("--skip-relevance", action="store_true", help="keep the stored relevance-pack scores")
    ap.add_argument("--skip-summaries", action="store_true", help="do not generate summaries")
    ap.add_argument("--no-export", action="store_true", help="do not rewrite results/*.jsonl at the end")
    ap.add_argument("--serve", action="store_true", help="start the review UI when done")
    ap.add_argument("--host", default="127.0.0.1", help="with --serve (use 0.0.0.0 in a container)")
    ap.add_argument("--port", type=int, default=8000, help="with --serve")
    ap.add_argument("--export-every", type=float, metavar="MIN",
                    help="with --serve: rewrite results/ every MIN minutes when edits changed it, and on shutdown")
    a = ap.parse_args(argv)

    t0 = time.time()
    offline = a.offline
    if not offline and not config.LLM_API_KEY:
        print("LLM_API_KEY is not set -> offline run: the committed results/ snapshot is used, no LLM is called.\n"
              "Set LLM_NAME, LLM_BASE_URL and LLM_API_KEY (environment or .env) for a full run.", flush=True)
        offline = True
    print(f"suva run: pool={a.pool} top={a.top} mode={'offline' if offline else 'full'} "
          f"model={config.LLM_NAME} endpoint={config.LLM_BASE_URL if not offline else '-'}", flush=True)

    # 1. database: decisions from data/, Suva's examples + labels, results/ snapshot (only into an empty DB)
    t = _step(1, f"database {config.DB_PATH}")
    if not any((config.DATA_DIR / p / "decisions").is_dir() for p in config.POOLS):
        print(f"no decisions under {config.DATA_DIR}: download the data first (README, Quick start)", file=sys.stderr)
        return 2
    c = store.init()
    print(f"   {c.execute('SELECT count(*) FROM decisions').fetchone()[0]} decisions, "
          f"{c.execute('SELECT count(*) FROM triage').fetchone()[0]} triage rows, "
          f"{c.execute('SELECT count(*) FROM summaries').fetchone()[0]} summaries")
    _done(t)

    if not offline and not (a.skip_triage and a.skip_summaries):
        err = check_llm()
        if err:
            print(f"LLM endpoint {config.LLM_BASE_URL} ({config.LLM_NAME}) does not answer: {err}\n"
                  "Fix the three LLM_* variables, or run `suva run --offline`.", file=sys.stderr)
            return 1

    failed = []
    # 2. triage (suva triage): the estimate is refitted from the labels; Apertus decides each candidate (cached),
    #    and its reading of the legal question goes into the explanation
    t = _step(2, f"triage {a.pool}")
    if offline or a.skip_triage:
        print("   skipped (stored scores are used)")
    else:
        from . import triage
        if triage.main(["--pool", a.pool]):
            failed.append("triage")
    _done(t)

    # 2b. relevance pack (suva relevance), the second score behind the UI's method toggle: legal-point card +
    #     grounded judge for the gated rulings; artifacts are kept in the relevance table, so re-runs only read new ones
    t = _step("2b", f"relevance pack {a.pool}")
    if offline or a.skip_relevance:
        print("   skipped (stored relevance scores are used)")
    else:
        from . import relevance
        if relevance.main(["--pool", a.pool]):
            failed.append("relevance")
    _done(t)

    # 3. summaries (suva summarize) for the N best-scored decisions; stored ones are kept
    t = _step(3, f"DE + FR summaries of the top {a.top}")
    if offline or a.skip_summaries:
        print("   skipped (stored summaries are used)")
    else:
        from . import summarize
        if summarize.main(["--pool", a.pool, "--top", str(a.top)]):
            failed.append("summarize")  # partial: the decisions that did succeed are stored
    _done(t)

    # 4. snapshot to results/ (committed), so the UI can be started without any LLM
    t = _step(4, f"results snapshot {config.RESULTS_DIR}")
    if offline or a.no_export:
        print("   skipped (nothing new to export)" if offline else "   skipped (--no-export)")
    else:
        store.rebuild_fts(c)  # new summaries become searchable
        store.export_results(c)
        from .triage.core import MODEL_PATH
        if MODEL_PATH.exists():  # the fitted model, so a fresh clone can show "How we got this score"
            shutil.copyfile(MODEL_PATH, config.RESULTS_DIR / MODEL_PATH.name)
        print("   wrote " + ", ".join(f"{x}.jsonl" for x in store.RESULT_TABLES))
    _done(t)

    report(c, a.pool, a.top)
    c.close()
    print(f"\nfinished in {time.time() - t0:.0f}s" + (f"; {', '.join(failed)} reported errors (re-run to retry)"
                                                    if failed else ""))
    if a.serve:
        from . import api
        last = None
        if a.export_every:
            start_exporter(a.export_every)
            last = _state(store.connect())
        rc = int(api.main(["--host", a.host, "--port", str(a.port)]) or 0)
        if a.export_every:  # uvicorn returned after SIGTERM / Ctrl-C: keep the last edits
            export_if_changed(last)
        return rc
    print(f"review UI: uv run suva serve   ->   http://127.0.0.1:{a.port}/")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
