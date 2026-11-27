"""Web UI + JSON API for the lawyers' review of triage scores and summaries.

    suva serve [--host 127.0.0.1] [--port 8000]

Everything the browser needs (HTML/CSS/JS) is served from src/suva/web/; no CDN,
no web fonts, no build step, so it runs air-gapped.
"""
from __future__ import annotations

import argparse


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="suva serve", description="Start the review UI and its API.")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--workers", type=int, default=2, help="parallel background jobs (LLM calls)")
    a = p.parse_args(argv)

    import uvicorn

    from .. import store
    from .app import create_app

    store.init().close()
    app = create_app(job_workers=a.workers)
    print(f"Suva review UI on http://{a.host}:{a.port}/", flush=True)
    uvicorn.run(app, host=a.host, port=a.port, log_level="warning")
    return 0


def __getattr__(name: str):  # `from suva.api import app` without starting anything
    if name == "app":
        from .app import create_app
        return create_app()
    raise AttributeError(name)
