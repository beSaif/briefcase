"""`suva` command line — one entry point, each stage lives in its own module.

  suva db init|export|import|fts      build / snapshot the SQLite store
  suva triage ...                     relevance scoring        (suva.triage.main)
  suva relevance ...                  relevance pack: cards + judge, the second score (suva.relevance.main)
  suva summarize ...                  DE + FR summaries        (suva.summarize.main)
  suva serve ...                      web UI + API             (suva.api.main)
  suva run ...                        end-to-end pipeline      (suva.pipeline.main)
"""
from __future__ import annotations

import importlib
import sys

STAGES = {"triage": "suva.triage", "relevance": "suva.relevance", "summarize": "suva.summarize", "serve": "suva.api", "run": "suva.pipeline"}


def _db(argv: list[str]) -> int:
    from . import store
    cmd = argv[0] if argv else "init"
    if cmd == "init":
        c = store.init()
    elif cmd == "export":
        c = store.connect(); store.export_results(c)
    elif cmd == "import":
        c = store.connect(); store.import_results(c); store.rebuild_fts(c)
    elif cmd == "fts":
        c = store.connect(); store.rebuild_fts(c)
    else:
        print(__doc__); return 2
    for t in ("decisions", "triage", "summaries", "examples", "labels", "feedback"):
        print(f"{t:10s} {c.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__); return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == "db":
        return _db(rest)
    if cmd in STAGES:
        return int(importlib.import_module(STAGES[cmd]).main(rest) or 0)
    print(f"unknown command {cmd!r}\n{__doc__}"); return 2


if __name__ == "__main__":
    sys.exit(main())
