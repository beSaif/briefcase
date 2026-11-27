"""SQLite store: ingest, results/ export -> import round trip, init() importing the snapshot."""
from __future__ import annotations

import json

from conftest import DECISIONS

from suva import config, store


def _fake_decision(did="01-01-2026-8C_1-2026", case="8C_1/2026"):
    return {"docid": f"aza://{did}", "case_number": case, "language": "de",
            "index": {"decision_date": "2026-01-01", "chamber": "8C", "subject_area": "Unfallversicherung",
                      "title": "Unfallversicherung (Kausalzusammenhang)", "starred": True},
            "header": "Urteil vom 1. Januar 2026", "facts": "A.", "considerations": "1. Suva ...",
            "dispositive": "1. Die Beschwerde wird abgewiesen.", "full_text": "Urteil ... Suva ... abgewiesen."}


def test_decision_record_flattens_json():
    r = store.decision_record(_fake_decision())
    assert r["id"] == "01-01-2026-8C_1-2026"          # 'aza://' stripped
    assert r["case_number"] == "8C_1/2026" and r["starred"] == 1 and r["chars"] == len(r["full_text"])


def test_roundtrip_export_import(db_path, tmp_path):
    c = store.connect(db_path)
    store.upsert_decision(c, store.decision_record(_fake_decision()), "q2-2026-decided")
    did = "01-01-2026-8C_1-2026"
    signals = [{"key": "area", "label_de": "Unfallversicherung", "label_fr": "assurance-accidents", "weight": 1.2}]
    store.upsert_triage(c, did, score=91.5, band="high", rule_score=40.0, explanation_de="Grund ä",
                        explanation_fr="motif é", signals=signals, model="m")
    store.upsert_summary(c, did, "de", title="BGer-Urteil 8C_1/2026", text="Text «ä»", meta={"checks": [1]})
    store.upsert_summary(c, did, "fr", title="Arrêt du TF 8C_1/2026", text="Texte", status="approved")
    c.execute("INSERT INTO overrides VALUES(?,?,?,?,?)", (did, 1, None, "wichtig", store.now()))
    c.commit()
    store.add_feedback(c, did, "override", {"relevant": True})
    out = tmp_path / "results"
    store.export_results(c, out)
    assert sorted(p.name for p in out.iterdir()) == sorted(f"{t}.jsonl" for t in store.RESULT_TABLES)

    c2 = store.connect(tmp_path / "other.db")
    store.import_results(c2, out)
    for t in store.RESULT_TABLES:
        assert store.rows(c, f"SELECT * FROM {t} ORDER BY 1, 2") == store.rows(c2, f"SELECT * FROM {t} ORDER BY 1, 2"), t
    assert json.loads(store.row(c2, "SELECT signals FROM triage")["signals"]) == signals
    # importing twice is idempotent (INSERT OR REPLACE on the primary keys)
    store.import_results(c2, out)
    assert c2.execute("SELECT count(*) FROM summaries").fetchone()[0] == 2


def test_fts_indexes_text_and_summaries(db_path):
    c = store.connect(db_path)
    store.upsert_decision(c, store.decision_record(_fake_decision()), "q2-2026-decided")
    store.upsert_summary(c, "01-01-2026-8C_1-2026", "de", title="t", text="Zehenverletzung beim Fussball")
    store.rebuild_fts(c)
    hit = c.execute("SELECT id FROM search_fts WHERE search_fts MATCH ?", ('"zehenverletzung"',)).fetchall()
    assert [h[0] for h in hit] == ["01-01-2026-8C_1-2026"]


def test_small_db_has_snapshot_rows(small_db):
    c = small_db
    assert c.execute("SELECT count(*) FROM decisions").fetchone()[0] == len(DECISIONS)
    assert c.execute("SELECT count(*) FROM examples").fetchone()[0] >= 50
    # labels resolve to decisions in the DB: 8C_275/2025 is on Suva's 2025 Q4 list
    assert store.row(c, "SELECT quarter FROM labels WHERE decision_id=?", ("01-12-2025-8C_275-2025",))["quarter"] == "2025 Q4"
    if (config.RESULTS_DIR / "triage.jsonl").exists():
        assert c.execute("SELECT count(*) FROM triage").fetchone()[0] == len(DECISIONS)


def test_init_imports_snapshot_into_empty_db(db_path, tmp_path, monkeypatch):
    """store.init() on a fresh DB pulls in results/ (what a judge gets without any LLM)."""
    data = tmp_path / "data"
    (data / "q2-2026-decided" / "decisions").mkdir(parents=True)
    (data / "q2-2026-decided" / "decisions" / "01-01-2026-8C_1-2026.json").write_text(
        json.dumps(_fake_decision()), encoding="utf-8")
    res = tmp_path / "results"
    res.mkdir()
    (res / "triage.jsonl").write_text(json.dumps({"id": "01-01-2026-8C_1-2026", "score": 77.0, "band": "high"}) + "\n")
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "RESULTS_DIR", res)
    c = store.init(pools=["q2-2026-decided"], verbose=False)
    assert store.row(c, "SELECT score FROM triage")["score"] == 77.0
    assert c.execute("SELECT count(*) FROM search_fts").fetchone()[0] == 1
    # idempotent: a second init neither duplicates nor re-imports over newer rows
    store.upsert_triage(c, "01-01-2026-8C_1-2026", score=12.0, band="low")
    c2 = store.init(pools=["q2-2026-decided"], verbose=False)
    assert store.row(c2, "SELECT score FROM triage")["score"] == 12.0
    assert c2.execute("SELECT count(*) FROM decision_pools").fetchone()[0] == 1
