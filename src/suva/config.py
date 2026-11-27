"""Paths and environment configuration.

The three mandatory variables (see README) are LLM_NAME, LLM_BASE_URL and
LLM_API_KEY.  They are read from the process environment, falling back to a
`.env` file in the repository root.  Nothing else in the code base hard-codes
an endpoint, so the project runs unchanged against any OpenAI-compatible
Apertus v1.5 deployment (Keera/CSCS gateway, on-prem vLLM, Azure, ...).
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("SUVA_ROOT") or Path(__file__).resolve().parents[2])
DATA_DIR = Path(os.environ.get("SUVA_DATA_DIR") or ROOT / "data")
JUDGEMENTS_DIR = ROOT / "judgements"          # Suva's human example summaries + Excel list
RESULTS_DIR = ROOT / "results"                # committed snapshot of pipeline outputs (JSONL/CSV)
VAR_DIR = Path(os.environ.get("SUVA_VAR_DIR") or ROOT / "var")  # runtime state, git-ignored
DB_PATH = Path(os.environ.get("SUVA_DB") or VAR_DIR / "suva.db")
LLM_CACHE_PATH = VAR_DIR / "llm_cache.db"

POOLS = ("train", "q2-2026", "q2-2026-decided")


def _load_dotenv() -> None:
    f = ROOT / ".env"
    if not f.exists():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

LLM_NAME = os.environ.get("LLM_NAME", "apertus-v1-5-70b")
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://gateway.keera.ch/api/v1").rstrip("/")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
# Optional: a cheaper Apertus v1.5 model for high-volume pre-screening.
LLM_FAST_NAME = os.environ.get("LLM_FAST_NAME", "apertus-v1-5-8b")
LLM_CONCURRENCY = int(os.environ.get("LLM_CONCURRENCY", "8"))
