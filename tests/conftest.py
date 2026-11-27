"""Offline test setup: no LLM, no network, temp DB.

The environment is pinned *before* any `suva` import, because suva.config reads it at import time:
no API key (so suva.llm refuses to call out), an unroutable endpoint as a second guard, and a
temporary var/ (DB + LLM cache) so the developer's var/suva.db is never touched.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REAL_VAR = ROOT / "var"
_TMP_VAR = tempfile.mkdtemp(prefix="suva-test-var-")
os.environ.update({"LLM_API_KEY": "", "LLM_BASE_URL": "http://127.0.0.1:9/v1", "LLM_NAME": "apertus-v1-5-70b",
                   "SUVA_VAR_DIR": _TMP_VAR, "SUVA_DB": str(Path(_TMP_VAR) / "suva.db")})

import pytest  # noqa: E402

from suva import config, store  # noqa: E402

# A few real decisions, with the pools they belong to:
#   8C_137/2025  FR, accident insurance, rank 1 in q2-2026-decided (production model)
#   8C_254/2025  DE, accident insurance, rank 2 in q2-2026-decided
#   8C_642/2025  FR, supplementary benefits, near-zero score
#   8C_275/2025  DE, train pool, on Suva's 2025 Q4 list (scored by the out-of-fold model)
DECISIONS = {
    "08-04-2026-8C_137-2025": ("q2-2026-decided", "q2-2026"),
    "23-06-2026-8C_254-2025": ("q2-2026-decided",),
    "04-05-2026-8C_642-2025": ("q2-2026-decided", "q2-2026"),
    "01-12-2025-8C_275-2025": ("train",),
}


def decision_file(did: str) -> Path | None:
    for pool in DECISIONS[did]:
        f = config.DATA_DIR / pool / "decisions" / f"{did}.json"
        if f.exists():
            return f
    return None


def snapshot_rows(table: str, ids: set[str] | None = None) -> list[dict]:
    f = config.RESULTS_DIR / f"{table}.jsonl"
    if not f.exists():
        return []
    out = [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [r for r in out if ids is None or r.get("id") in ids]


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    p = tmp_path / "suva.db"
    monkeypatch.setattr(config, "DB_PATH", p)
    return p


@pytest.fixture
def small_db(db_path, tmp_path):
    """Temp DB with the decisions above, Suva's examples + labels, and their rows of the results/ snapshot."""
    files = {did: decision_file(did) for did in DECISIONS}
    if not all(files.values()):
        pytest.skip("data/ not downloaded (see README, Quick start)")
    c = store.connect(db_path)
    for did, f in files.items():
        rec = store.decision_record(json.loads(f.read_text(encoding="utf-8")))
        for pool in DECISIONS[did]:
            store.upsert_decision(c, rec, pool)
    c.commit()
    store.load_examples_and_labels(c)
    snap = tmp_path / "snapshot"
    snap.mkdir()
    for t in store.RESULT_TABLES:
        with open(snap / f"{t}.jsonl", "w", encoding="utf-8") as fh:
            for r in snapshot_rows(t, set(DECISIONS)):
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    store.import_results(c, snap)
    store.rebuild_fts(c)
    yield c
    c.close()
