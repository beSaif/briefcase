"""What the lawyer meant: an instruction applied to the text, the intention behind an edit kept as a lesson."""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from suva import llm
from suva.api.app import create_app
from suva.summarize import intent as I
from suva.summarize import lessons as L

TOP = "08-04-2026-8C_137-2025"
DRAFT = "Die Suva hat die Leistungen eingestellt. Das Bundesgericht gibt ihr recht, weil der Kausalzusammenhang fehlt."
EDIT = "Die Suva stellte die Leistungen ein. Das Bundesgericht gibt ihr recht, weil der Kausalzusammenhang fehlt."
FORMAL = "Die Suva stellte die Versicherungsleistungen ein. Das Bundesgericht bestätigt dies mangels Kausalzusammenhangs."


def test_without_a_model_the_lawyers_words_are_the_rule():
    got, how = I.understand(DRAFT, EDIT, "Formeller formulieren.", "Für die Publikation.", "de")
    assert how == "rules"
    assert got == {"intention": "Formeller formulieren.", "why": "Für die Publikation.", "general": True,
                   "rule_de": "Formeller formulieren.", "rule_fr": "Formeller formulieren."}
    assert I.understand(DRAFT, EDIT, "", "", "de") == (None, "rules")
    with pytest.raises(llm.LLMError):
        I.revise("T", EDIT, "Formeller formulieren.", "", "de")


@pytest.fixture
def client(small_db):
    with TestClient(create_app(job_workers=1)) as cl:
        yield cl


def _wait(client, kind="intent"):
    for _ in range(200):
        js = [j for j in client.get("/api/jobs", params={"decision_id": TOP}).json() if j["kind"] == kind]
        if js and all(j["status"] in ("done", "error") for j in js):
            return js
        time.sleep(0.05)
    raise AssertionError(f"{kind} job did not finish")


def _put(client, text, **kw):
    return client.put(f"/api/decisions/{TOP}/summaries/de", json={"title": "T", "text": text, **kw}).json()


def test_instruction_without_a_model_is_kept_but_not_applied(client, small_db):
    _put(client, DRAFT)
    r = _put(client, EDIT, instruction="Formeller formulieren.", reason="Für die Publikation.", approve=True)
    assert r["status"] == "edited"                     # nothing is approved before the revision is read
    assert r["intent_job"]["kind"] == "intent"
    assert all(j["status"] == "done" for j in _wait(client))
    it = client.get(f"/api/edits/{r['edit_fid']}/intent").json()
    assert it["status"] == "done" and it["revise_error"] == "llm_error" and it["revised"] is None
    assert it["intention"] == "Formeller formulieren." and it["why"] == "Für die Publikation."
    les = it["lesson"]
    assert les["kind"] == "intention" and les["status"] == "candidate" and les["why"] == "Für die Publikation."
    assert not it["can_undo"]
    assert client.get(f"/api/decisions/{TOP}").json()["summaries"]["de"]["text"] == EDIT
    assert L.for_prompt(small_db, "de") == []          # a candidate until the lawyer keeps it
    client.patch(f"/api/lessons/{les['lid']}", json={"status": "active"})
    assert [x["rule"] for x in L.for_prompt(small_db, "de")] == ["Formeller formulieren."]


def test_a_plain_edit_without_a_model_opens_no_intent(client):
    _put(client, DRAFT)
    r = _put(client, EDIT)
    assert "intent_job" not in r and client.get(f"/api/edits/{r['edit_fid']}/intent").status_code == 404


def test_apertus_revises_learns_and_can_be_undone(client, small_db, monkeypatch):
    def fake(messages, **kw):
        if "You revise" in messages[0]["content"]:
            assert "Formeller formulieren." in messages[1]["content"]
            return {"title": "T", "text": FORMAL}
        return {"intention": "Die Zusammenfassung soll förmlicher sein.", "why": "Sie wird publiziert.",
                "general": True, "rule_de": "Förmlich formulieren.", "rule_fr": "Rédiger dans un registre formel."}
    monkeypatch.setattr(I.llm, "chat_json", fake)
    _put(client, DRAFT)
    r = _put(client, EDIT, instruction="Formeller formulieren.")
    _wait(client)
    it = client.get(f"/api/edits/{r['edit_fid']}/intent").json()
    assert it["revised"]["text"] == FORMAL and it["base"]["text"] == EDIT and it["can_undo"]
    assert it["intention"] == "Die Zusammenfassung soll förmlicher sein." and it["lesson"]["rule_fr"].startswith("Rédiger")
    d = client.get(f"/api/decisions/{TOP}").json()
    assert d["summaries"]["de"]["text"] == FORMAL and d["summaries"]["de"]["status"] == "edited"
    kinds = [f["kind"] for f in client.get("/api/feedback").json()["items"]]
    assert "summary_revise" in kinds

    u = client.post(f"/api/edits/{r['edit_fid']}/intent/undo").json()
    assert u["undone"] and not u["can_undo"] and u["summary"]["text"] == EDIT
    assert client.post(f"/api/edits/{r['edit_fid']}/intent/undo").status_code == 409

    # the same instruction on a later edit counts toward the same lesson
    r2 = _put(client, DRAFT, instruction="Formeller formulieren.")
    _wait(client)
    again = client.get(f"/api/edits/{r2['edit_fid']}/intent").json()["lesson"]
    assert again["lid"] == it["lesson"]["lid"] and again["seen"] == 2


def test_a_newer_save_is_not_overwritten_by_a_late_revision(small_db, monkeypatch):
    monkeypatch.setattr(I.llm, "chat_json", lambda m, **kw: {"title": "T", "text": FORMAL} if "You revise" in m[0]["content"]
                        else {"intention": "x", "general": False})
    from suva import store
    store.upsert_summary(small_db, TOP, "de", title="T", text="Neuer Text des Anwalts, später gespeichert.", status="edited")
    fid = store.add_feedback(small_db, TOP, "summary_edit", {"lang": "de", "before": {"text": DRAFT}, "after": {"title": "T", "text": EDIT}})
    I.open_intent(small_db, fid, TOP, "de", "Formeller formulieren.", "")
    assert I.learn(small_db, TOP) == {"revised": 0, "learned": 0}
    row = store.row(small_db, "SELECT * FROM intents WHERE fid=?", (fid,))
    assert row["revise_error"] == "stale" and row["lid"] is None and row["intention"] == "x"


def test_an_unchanged_revision_is_not_saved_and_intentions_stay_apart(small_db, monkeypatch):
    from suva import store
    monkeypatch.setattr(I.llm, "chat_json", lambda m, **kw: {"title": "T", "text": EDIT} if "You revise" in m[0]["content"]
                        else {"intention": "Förmlich.", "general": True, "rule_de": "Förmlich formulieren.", "rule_fr": "Formel."})
    store.upsert_summary(small_db, TOP, "de", title="T", text=EDIT, status="edited")
    # a word-level lesson with the same inserted words is not the same lesson as the intention
    style = L.add(small_db, {"kind": "style", "old": "", "new": "Formeller formulieren.", "rule_de": "x", "rule_fr": "x"}, TOP, "de", 1)
    fid = store.add_feedback(small_db, TOP, "summary_edit", {"lang": "de", "before": {"text": DRAFT}, "after": {"title": "T", "text": EDIT}})
    I.open_intent(small_db, fid, TOP, "de", "Formeller formulieren.", "")
    assert I.learn(small_db, TOP) == {"revised": 0, "learned": 1}
    row = store.row(small_db, "SELECT * FROM intents WHERE fid=?", (fid,))
    assert row["revise_error"] == "unchanged" and row["revised"] is None and row["lid"] != style
    assert [f for f in store.rows(small_db, "SELECT kind FROM feedback WHERE kind='summary_revise'")] == []
