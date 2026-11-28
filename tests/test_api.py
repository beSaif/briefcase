"""API smoke tests with FastAPI's TestClient against the small temp DB (no LLM)."""
from __future__ import annotations

import time

import pytest
from conftest import DECISIONS
from fastapi.testclient import TestClient

from suva import store
from suva.api import original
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


def test_original_ruling(client):
    if original.path_of(TOP) is None:
        pytest.skip("crawled bger.ch page not in data/ (the release zip has the parsed texts only)")
    paras =client.get(f"/api/decisions/{TOP}/original").json()["paras"]
    nums = [p["n"] for p in paras if "n" in p]
    assert nums[:3] == ["1", "2", "3"] and "4.4.3" in nums and "5.5" in nums
    cons = next(p for p in paras if p.get("n") == "4.4.3")
    assert cons["sec"] == "considerations" and cons["runs"][0] == {"t": "4.4.3.", "b": 1}
    assert any(r.get("ref") == "art" for r in cons["runs"])
    assert [p["sec"] for p in paras if p.get("head")] == ["facts", "considerations", "dispositive"]
    assert client.get("/api/decisions/does-not-exist/original").status_code == 404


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
    assert fb["learn"] == {"expert_summaries": 1, "overrides": 1, "lessons": 0}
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
    j = client.post(f"/api/decisions/{TOP}/jobs", json={"kind": "summarize", "force": True, "langs": ["fr"]}).json()
    for _ in range(300):
        j = next(x for x in client.get("/api/jobs").json() if x["id"] == j["id"])
        if j["status"] in ("done", "error"):
            break
        time.sleep(0.1)
    assert j["status"] == "error" and j["error_code"] == "llm_error", j
    assert client.get("/api/meta").status_code == 200


def test_approved_summary_is_not_regenerated(client):
    """A forced regenerate must not replace an approved summary: the lawyer reopens it first."""
    r = client.put(f"/api/decisions/{TOP}/summaries/de",
                   json={"title": "BGer-Urteil 8C_137/2025", "text": "Freigegebener Text.", "approve": True})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    r = client.post(f"/api/decisions/{TOP}/jobs", json={"kind": "summarize", "force": True, "langs": ["de"]})
    assert r.status_code == 409 and r.json()["detail"] == "approved_locked:de"
    # bulk regenerate skips it instead of failing the whole batch
    assert client.post("/api/jobs", json={"ids": [TOP], "kind": "summarize", "force": True, "langs": ["de"]}).json() == []
    assert client.get(f"/api/decisions/{TOP}").json()["summaries"]["de"]["text"] == "Freigegebener Text."
    # reopened, it may be regenerated again
    client.post(f"/api/decisions/{TOP}/summaries/de/status", json={"status": "edited"})
    r = client.post(f"/api/decisions/{TOP}/jobs", json={"kind": "summarize", "force": True, "langs": ["de"]})
    assert r.status_code == 200


def test_chat_without_key_fails_cleanly(client):
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "Which rulings matter?"}]})
    assert r.status_code == 502 and "llm_error" in r.json()["detail"]
    assert client.post("/api/chat", json={"messages": [{"role": "user", "content": "x"}],
                                          "decision_id": "does-not-exist"}).status_code == 404


def test_chat_streams_an_answer_with_links(client, monkeypatch):
    import json as _json

    from suva import llm
    seen = {}

    def fake_keywords(msgs, **kw):
        return {"topic": True, "keywords": ["Integritätsentschädigung", "intégrité"]}

    def fake_stream(msgs, **kw):
        seen["system"] = msgs[0]["content"]
        yield "8C_137/2025 is about "
        yield "integrity compensation; 9C_999/2099 is made up."

    monkeypatch.setattr(llm, "chat_json", fake_keywords)
    monkeypatch.setattr(llm, "chat_stream", fake_stream)
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "What is this ruling about?"}],
                                       "decision_id": TOP, "lang": "de"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/x-ndjson")
    events = [_json.loads(line) for line in r.text.splitlines() if line.strip()]
    assert events[0]["type"] == "meta" and events[0]["scope"] == "ruling"
    assert [e["text"] for e in events if e["type"] == "delta"] == ["8C_137/2025 is about ",
                                                                   "integrity compensation; 9C_999/2099 is made up."]
    done = events[-1]
    assert done["type"] == "done" and [c["case_number"] for c in done["cites"]] == ["8C_137/2025"]
    assert done["cites"][0]["id"] == TOP
    assert "Open ruling" in seen["system"] and "8C_137/2025" in seen["system"] and "German" in seen["system"]


def test_chat_greeting_needs_no_model(client):
    """A plain hello is answered at once in the UI language, without Apertus (no key in tests)."""
    import json as _json
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "Hallo!"}], "lang": "de"})
    assert r.status_code == 200
    done = [_json.loads(x) for x in r.text.splitlines() if x.strip()][-1]
    assert done["type"] == "done" and done["answer"].startswith("Hallo!") and done["cites"] == []
