"""`suva run` without an API key: falls back to the offline path (DB + committed snapshot, no LLM)."""
from __future__ import annotations

import json

from suva import cli, config, pipeline, store


def test_run_offline_without_key(db_path, tmp_path, monkeypatch, capsys):
    data = tmp_path / "data" / "q2-2026-decided" / "decisions"
    data.mkdir(parents=True)
    did = "01-04-2026-8C_9-2026"
    (data / f"{did}.json").write_text(json.dumps({
        "docid": did, "case_number": "8C_9/2026", "language": "de",
        "index": {"decision_date": "2026-04-01", "chamber": "8C", "title": "Unfallversicherung"},
        "full_text": "Suva"}), encoding="utf-8")
    res = tmp_path / "results"
    res.mkdir()
    (res / "triage.jsonl").write_text(json.dumps({"id": did, "score": 88.0, "band": "high"}) + "\n")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "RESULTS_DIR", res)
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    assert cli.main(["run"]) == 0
    out = capsys.readouterr().out
    assert "offline" in out and "8C_9/2026" in out and "suva serve" in out
    assert store.row(store.connect(), "SELECT score FROM triage WHERE id=?", (did,))["score"] == 88.0
    assert (res / "triage.jsonl").read_text().count("\n") == 1      # offline never rewrites the snapshot


def test_run_without_data(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "nothing")
    assert pipeline.main(["--offline"]) == 2


def test_export_if_changed(db_path, tmp_path, monkeypatch):
    res = tmp_path / "results"
    monkeypatch.setattr(config, "RESULTS_DIR", res)
    c = store.connect()
    assert pipeline.export_if_changed(None) and not res.exists()     # empty DB: never exported
    store.upsert_decision(c, {"id": "x", "case_number": "8C_1/2026"}, "q2-2026-decided")
    store.upsert_triage(c, "x", score=60.0, band="high")
    s1 = pipeline.export_if_changed(None)
    assert (res / "triage.jsonl").read_text().count("\n") == 1
    (res / "triage.jsonl").unlink()
    assert pipeline.export_if_changed(s1) == s1 and not (res / "triage.jsonl").exists()   # unchanged: no write
    store.add_feedback(c, "x", "override", {"relevant": True})
    pipeline.export_if_changed(s1)
    assert (res / "feedback.jsonl").read_text().count("\n") == 1
