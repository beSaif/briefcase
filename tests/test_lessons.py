"""Learning from edits: splitting an edit, proposing lessons without a model, confirming them, using them."""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from suva.api.app import create_app
from suva.summarize import lessons as L
from suva import store
from suva.summarize import prompts

TOP = "08-04-2026-8C_137-2025"
BEFORE = ("Die Suva bestätigte mit Einspruchsentscheid vom 3. Mai 2024 die Leistungseinstellung. "
          "Das Bundesgericht erinnert daran, dass der natürliche Kausalzusammenhang erforderlich ist.")
AFTER = ("Die Suva bestätigte mit Einspracheentscheid vom 5. Mai 2024 die Leistungseinstellung. "
         "Das Bundesgericht erinnert daran, dass der natürliche Kausalzusammenhang erforderlich ist.")


def test_changes_keep_a_term_and_a_date_apart():
    chs = L.changes(BEFORE, AFTER)
    assert [(c["old"], c["new"]) for c in chs] == [("Einspruchsentscheid", "Einspracheentscheid"), ("3.", "5.")]
    assert "[Einspracheentscheid]" in chs[0]["context"]


def test_without_a_model_only_word_swaps_without_digits_are_proposed():
    props, how, labels = L.propose(BEFORE, AFTER, "de")      # tests run without an LLM key
    assert how == "rules"
    assert [(p["kind"], p["term_old"], p["term_new"], p["n"]) for p in props] == [
        ("terminology", "Einspruchsentscheid", "Einspracheentscheid", 1)]
    assert [(lb["n"], lb["kind"]) for lb in labels] == [(1, "terminology"), (2, "unchecked")]
    assert L.propose(BEFORE, BEFORE, "de") == ([], "none", [])


def test_segments_number_changes_like_the_scan_and_keep_paragraphs():
    segs = L.segments("A alt B.\n\nC D", "A neu B.\n\nC D E")
    assert [s for s in segs if "n" in s] == [{"n": 1, "old": "alt", "new": "neu", "tail": " "},
                                            {"n": 2, "old": "", "new": "E", "tail": ""}]
    final = "".join(s.get("text") or (s["new"] + s["tail"]) for s in segs)
    assert final == "A neu B.\n\nC D E"


def test_apply_terms_whole_words_only():
    text, used = L.apply_terms("Einspruchsentscheid; Einspruchsentscheide bleiben.",
                               [{"lid": 7, "old": "Einspruchsentscheid", "new": "Einspracheentscheid"}])
    assert text == "Einspracheentscheid; Einspruchsentscheide bleiben." and used == [7]
    assert L.apply_terms("nichts", [{"lid": 7, "old": "x", "new": "y"}]) == ("nichts", [])


def _les(kind, old, new, rule_de, rule_fr="", term=None):
    return {"kind": kind, "old": old, "new": new, "rule_de": rule_de, "rule_fr": rule_fr,
            "term_old": term and term[0], "term_new": term and term[1]}


def test_same_swap_is_one_lesson_whatever_the_rule_says(tmp_path):
    c = store.connect(tmp_path / "t.db")
    kept = L.add(c, _les("style", "konkreten", "vorliegenden", "Verwenden Sie stets «vorliegenden» statt «konkreten»."), "x", "de", 1)
    c.execute("UPDATE lessons SET status='active', lang='both' WHERE lid=?", (kept,))
    other = L.add(c, _les("style", "erinnert daran,", "hält fest,", "«hält fest» statt «erinnert daran»."), "x", "de", 1)
    # the model words the rule differently and marks the kind differently: still the same swap
    again = _les("terminology", "Konkreten", "vorliegenden", "Schreibe «vorliegenden», um den Bezug zum Fall klar zu machen.")
    assert L._same(c, again, "de")["lid"] == kept
    assert L._same(c, _les("style", "erinnert daran", "hält fest", "anders formuliert"), "de")["lid"] == other
    # an empty French rule on both sides is not a match
    assert L._same(c, _les("style", "Vorfall", "Ereignis", "«Ereignis» statt «Vorfall»."), "de") is None
    # a German rule does not answer for a French edit
    c.execute("UPDATE lessons SET lang='de' WHERE lid=?", (other,))
    assert L._same(c, _les("style", "erinnert daran", "hält fest", "x"), "fr") is None


def test_learned_rules_block():
    assert prompts._learned_block([], "de") == ""
    b = prompts._learned_block(["«hält fest» statt «erinnert daran» schreiben."], "de")
    assert "Korrekturen" in b and "- «hält fest»" in b


@pytest.fixture
def client(small_db):
    with TestClient(create_app(job_workers=1)) as cl:
        yield cl


def _wait_lessons(client):
    for _ in range(100):
        js = [j for j in client.get("/api/jobs", params={"decision_id": TOP}).json() if j["kind"] == "lessons"]
        if js and all(j["status"] in ("done", "error") for j in js):
            return js
        time.sleep(0.05)
    raise AssertionError("lessons scan did not finish")


def test_edit_to_rule_to_prompt(client, small_db):
    put = lambda text: client.put(f"/api/decisions/{TOP}/summaries/de", json={"title": "T", "text": text})
    put(BEFORE)                                               # the AI draft the lawyer edits
    r = put(AFTER).json()
    assert r["lessons_job"]["kind"] == "lessons"
    assert all(j["status"] == "done" for j in _wait_lessons(client))

    cand = [l for l in client.get(f"/api/decisions/{TOP}").json()["lessons"] if l["status"] == "candidate"]
    term = next(l for l in cand if l["term_old"] == "Einspruchsentscheid")
    assert term["source_lang"] == "de" and term["kind"] == "terminology"
    assert L.for_prompt(small_db, "de") == []                 # nothing is used before a lawyer keeps it

    # the same edit again does not propose a duplicate
    put(BEFORE); put(AFTER); _wait_lessons(client)
    again = [l for l in client.get("/api/lessons").json()["items"] if l["term_old"] == "Einspruchsentscheid"]
    assert len(again) == 1 and again[0]["seen"] >= 2

    upd = client.patch(f"/api/lessons/{term['lid']}", json={"status": "active", "lang": "both",
                                                             "rule_de": "«Einspracheentscheid» schreiben.",
                                                             "rule_fr": "Écrire « décision sur opposition »."}).json()
    assert upd["status"] == "active" and upd["lang"] == "both"
    assert [x["rule"] for x in L.for_prompt(small_db, "fr")] == ["Écrire « décision sur opposition »."]
    assert L.terms(small_db, "de")[0]["new"] == "Einspracheentscheid"
    assert client.patch(f"/api/lessons/{term['lid']}", json={"rule_de": "  "}).status_code == 422
    assert client.patch("/api/lessons/99999", json={"status": "active"}).status_code == 404

    fb = client.get("/api/feedback").json()
    assert fb["learn"]["lessons"] == 1 and fb["kinds"]["lesson_confirm"] == 1

    # the review page: numbered text, each change with its kind, the term change linked to its lesson
    rv = client.get(f"/api/decisions/{TOP}/review", params={"lang": "de", "fid": term["source_fid"]}).json()
    assert rv["case_number"] == "8C_137/2025" and not rv["pending"]
    assert [(c["n"], c["kind"], bool(c.get("lid"))) for c in rv["changes"]] == [(1, "terminology", True), (2, "unchecked", False)]
    assert {l["lid"] for l in rv["lessons"]} == {term["lid"]}
    assert [x["new"] for x in rv["segments"] if "n" in x] == ["Einspracheentscheid", "5."]
    # the lawyer makes a rule of the date change after all: a candidate tied to change 2
    made = client.post("/api/lessons", json={"fid": rv["fid"], "n": 2}).json()
    assert made["status"] == "candidate" and made["old"] == "3." and made["new"] == "5."
    rv2 = client.get(f"/api/decisions/{TOP}/review", params={"fid": rv["fid"]}).json()
    assert rv2["changes"][1]["lid"] == made["lid"]
    assert client.post("/api/lessons", json={"fid": rv["fid"], "n": 9}).status_code == 404
    assert client.get(f"/api/decisions/{TOP}/review", params={"fid": 999999}).status_code == 404

    client.patch(f"/api/lessons/{term['lid']}", json={"status": "retired"})
    assert L.for_prompt(small_db, "de") == [] and L.terms(small_db, "de") == []
