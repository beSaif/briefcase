"""API smoke tests with FastAPI's TestClient against the small temp DB (no LLM)."""
from __future__ import annotations

import time

import pytest
from conftest import DECISIONS
from fastapi.testclient import TestClient

from suva import store
from suva.api.app import create_app

TOP = "08-04-2026-8C_137-2025"


@pytest.fixture
def client(small_db):
    with TestClient(create_app(job_workers=1)) as cl:
        yield cl


def test_index_and_static(client):
    r = client.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "/static/js/main.js" in r.text
    assert client.get("/static/app.css").status_code == 200
    assert client.get("/static/js/main.js").status_code == 200


def test_meta(client):
    m = client.get("/api/meta").json()
    assert m["counts"]["decisions"] == len(DECISIONS)
    assert m["llm"]["configured"] is False                 # tests run without a key
    assert {p["pool"] for p in m["pools"]} >= {"q2-2026-decided", "train"}


def test_decisions_list_and_detail(client, small_db):
    items = client.get("/api/decisions", params={"pool": "q2-2026-decided"}).json()["items"]
    assert {i["id"] for i in items} == {d for d, pools in DECISIONS.items() if "q2-2026-decided" in pools}
    d = client.get(f"/api/decisions/{TOP}").json()
    assert d["decision"]["case_number"] == "8C_137/2025"
    if small_db.execute("SELECT count(*) FROM triage").fetchone()[0]:
        assert d["triage"]["score"] > 50 and isinstance(d["triage"]["signals"], list)
    assert client.get("/api/decisions/does-not-exist").status_code == 404


def test_score_breakdown(client):
    r = client.get(f"/api/decisions/{TOP}/score-breakdown")
    assert r.status_code == 200
    b = r.json()
    assert "available" in b and "track_record" in b
    if b["available"]:
        assert b["matches"] and len(b["factors"]) == 12
    assert client.get("/api/decisions/does-not-exist/score-breakdown").status_code == 404


def test_search(client):
    r = client.get("/api/search", params={"q": "8C_137/2025"}).json()
    assert r["judgements"] and r["judgements"][0]["id"] == TOP and r["judgements"][0]["exact"]
    r = client.get("/api/search", params={"q": "accident"}).json()
    assert r["total"] >= 1


def test_lawyer_edits_are_logged_and_exported(client, small_db, tmp_path):
    r = client.put(f"/api/decisions/{TOP}/override", json={"relevant": True, "note": "Leitentscheid"})
    assert r.status_code == 200 and r.json()["override"]["relevant"] == 1
    r = client.put(f"/api/decisions/{TOP}/summaries/de",
                   json={"title": "BGer-Urteil 8C_137/2025", "text": "Von Hand verfasster Text.", "approve": True})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    fb = client.get("/api/feedback").json()
    assert set(fb["kinds"]) >= {"override", "summary_edit", "summary_approve"}
    assert fb["learn"] == {"expert_summaries": 1, "overrides": 1}
    c = store.connect()
    store.export_results(c, tmp_path / "out")
    assert "Von Hand verfasster Text." in (tmp_path / "out" / "summaries.jsonl").read_text(encoding="utf-8")
    assert TOP in (tmp_path / "out" / "overrides.jsonl").read_text(encoding="utf-8")


def test_exports(client):
    r = client.get("/api/export/list.csv", params={"pool": "q2-2026-decided"})
    assert r.status_code == 200 and "8C_137/2025" in r.content.decode("utf-8-sig")
    r = client.get("/api/export/list.xlsx", params={"pool": "q2-2026-decided"})
    assert r.status_code == 200 and r.content[:2] == b"PK"


def test_summarize_job_without_key_fails_cleanly(client):
    """Without LLM_API_KEY a summarise job must end as a visible error, not hang or crash the server."""
    j = client.post(f"/api/decisions/{TOP}/jobs", json={"kind": "summarize", "force": True}).json()
    for _ in range(300):
        j = next(x for x in client.get("/api/jobs").json() if x["id"] == j["id"])
        if j["status"] in ("done", "error"):
            break
        time.sleep(0.1)
    assert j["status"] == "error" and j["error_code"] == "llm_error", j
    assert client.get("/api/meta").status_code == 200
