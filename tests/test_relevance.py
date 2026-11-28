"""Relevance pack (suva.relevance): gate, features and scoring, parsing, store round trip, API. Offline: no LLM, no torch."""
from __future__ import annotations

import json
import sys

import numpy as np
import pytest
from conftest import ROOT, snapshot_rows

from suva import store
from suva.relevance import cards, gate, judge, score as S


def test_gate_matches_the_committed_snapshot(small_db):
    """A ruling has a relevance row exactly when it passes the gate (fixture: 3 accident rulings, 1 supplementary benefits)."""
    rows = {r["id"] for r in snapshot_rows("relevance")}
    if not rows:
        pytest.skip("results/relevance.jsonl not committed yet")
    for d in store.rows(small_db, "SELECT * FROM decisions"):
        assert (gate.check(d) is not None) == (d["id"] in rows), d["case_number"]


def test_outcome_and_judges():
    assert gate.outcome("1. Die Beschwerde wird abgewiesen.") == "dismissed"
    assert gate.outcome("1. Die Beschwerde wird teilweise gutgeheissen.") == "partly_upheld"
    assert gate.outcome("1. Auf die Beschwerde wird nicht eingetreten.") == "inadmissible"
    assert gate.outcome("1. Le recours est admis.") == "upheld"
    head = "Besetzung\nBundesrichterin Viscione, Präsidentin,\nBundesrichter Maillard, Bundesrichterin Heine,\nGerichtsschreiber X."
    assert gate.judge_count(head) == 3
    assert gate.check({"chamber": "8C", "subject_area": "Unfallversicherung", "dispositive": "Die Beschwerde wird abgewiesen.",
                       "header": head}) == {"area": "UV/MV", "outcome": "dismissed", "judges": 3}
    assert gate.check({"chamber": "8C", "subject_area": "Ergänzungsleistungen", "dispositive": "", "header": head}) is None
    assert gate.quarter("2025-11-03") == "2025 Q4" and gate.quarter("2026-04-01") == "2026 Q2"


def test_features_rule_flag_and_band():
    f = S.features("IV", "partly_upheld", {"court_action": "refine", "standard_of_review": "full", "winner": "insured"},
                   {"verdict": "new_aspect", "own_legal_point_bool": True})
    assert f["iv_not_dismissed"] == 1 and f["is_uv"] == 0 and f["card_rule_work"] == 1 and f["v_new_aspect"] == 1
    assert S.rule_flag(f)
    g = S.features("IV", "dismissed", None, None)
    assert not S.rule_flag(g) and sum(g.values()) == 0
    assert S.band(72.0, True) == "high" and S.band(30.0, True) == "medium" and S.band(80.0, False) == "low"


def test_fitted_model_ranks_and_keeps_rule_flags():
    rng = np.random.default_rng(0)
    rows = []
    for i in range(80):
        uv = i % 2 == 0
        rule_work = int(rng.random() < (0.7 if uv else 0.3))
        y = bool(uv and rule_work) or (not uv and rng.random() < 0.1)
        card = {"court_action": "refine" if rule_work else "apply_to_facts"}
        rows.append({"case_number": f"8C_{i}/2025", "y": y, "x": S.features("UV/MV" if uv else "IV", "dismissed", card, None)})
    fit = S.Fitted(rows)
    p = fit.proba(rows)
    assert S.auc(p, [r["y"] for r in rows]) > 0.8
    assert 0.0 <= fit.cut <= 1.0 and fit.describe()["n"] == 80


def test_judge_keeps_a_partly_parsed_answer(monkeypatch):
    replies = iter(['{"verdict": "applied", "own_legal_point": "vielleicht", "reason": "x"}',
                    '{"verdict": "???", "own_legal_point": "no"}', "no json"])
    monkeypatch.setattr(judge.llm, "chat", lambda *a, **k: next(replies))
    d = {"case_number": "8C_1/2025", "language": "de", "considerations": "2. Streitig ist, ob ...", "subject_area": "", "title": ""}
    a = judge.judge(d, [], {})
    assert a["verdict"] == "applied" and a["own_legal_point_bool"] is None and not a["parse_ok"]
    b = judge.judge(d, [], {})
    assert b["verdict"] is None and b["own_legal_point_bool"] is False
    assert judge.judge(d, [], {}) is None


def test_card_drops_an_invalid_court_action(monkeypatch):
    monkeypatch.setattr(cards.llm, "chat", lambda *a, **k: 'Denken … {"court_action": "remanded", "legal_question": "q"}')
    c = cards.card({"case_number": "8C_1/2025", "language": "fr"})
    assert c["court_action"] is None and c["legal_question"] == "q"


def test_prompts_are_the_verified_relevance_pack():
    pack = ROOT / "analysis" / "relevance_pack"
    if not pack.exists():
        pytest.skip("analysis/relevance_pack not present")
    sys.path.insert(0, str(pack))
    try:
        import prompts_card as pc
        import prompts_judge as pj
    finally:
        sys.path.remove(str(pack))
    from suva.relevance import prompts_card, prompts_judge
    assert prompts_card.CARD_PROMPTS == pc.CARD_PROMPTS and prompts_judge.JUDGE_PROMPTS == pj.JUDGE_PROMPTS


def test_store_round_trip(small_db, tmp_path):
    rows = store.rows(small_db, "SELECT * FROM relevance")
    if not rows:
        pytest.skip("results/relevance.jsonl not committed yet")
    store.export_results(small_db, tmp_path)
    again = [json.loads(x) for x in (tmp_path / "relevance.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {r["id"]: r["score"] for r in again} == {r["id"]: r["score"] for r in rows}


def test_api_serves_relevance_details(small_db):
    from fastapi.testclient import TestClient

    from suva.api.app import create_app
    if not store.rows(small_db, "SELECT 1 FROM relevance LIMIT 1"):
        pytest.skip("results/relevance.jsonl not committed yet")
    with TestClient(create_app(job_workers=1)) as c:
        assert "relevance" in c.get("/api/meta").json()
        d = c.get("/api/decisions/08-04-2026-8C_137-2025").json()
        rel = d["relevance"]
        assert isinstance(rel["card"], dict) and isinstance(rel["evidence"], list) and rel["closest_pick"]
        b = c.get("/api/decisions/08-04-2026-8C_137-2025/score-breakdown").json()
        assert "available" in b and "track_record" in b


def _linear():
    from suva.relevance import score as Sc
    n = len(Sc.FEATURES)
    coef = [1.5 if f == "is_uv" else 0.5 if f.startswith("card_rule") else -0.3 if f == "v_applied" else 0.0 for f in Sc.FEATURES]
    return Sc.Linear(Sc.FEATURES, [0.3] * n, [0.5] * n, coef, -0.4, 0.37, {"n": 220, "n_pos": 59, "quarters": ["2025 Q4", "2026 Q1"]})


def test_score_row_explains_the_score():
    from suva.relevance import core
    m = _linear()
    assert S.Linear.from_json(m.to_json()).proba({"is_uv": 1}) == pytest.approx(m.proba({"is_uv": 1}))
    d = {"id": "x", "case_number": "8C_1/2025", "subject_area": "Unfallversicherung", "chamber": "8C"}
    r = {"d": d, "g": {"area": "UV/MV", "outcome": "dismissed"}, "quarter": "2026 Q2", "policy": "all",
         "card": {"court_action": "refine", "standard_of_review": "full", "legal_question": "Gilt Art. 16 ATSG?"},
         "judge": {"verdict": "applied", "own_legal_point_bool": False, "reason": "r"},
         "evidence": [{"anchor": "8C_9/2025", "query_passage": {"label": "E. 4"}, "anchor_passage": {"label": "E. 3"}}]}
    rel, tri = core.score_row(r, {"prod": m, "oof_q4": m, "oof_q1": m}, "rel-test", None)
    assert rel["in_list"] == 1 and tri["band"] in ("high", "medium") and tri["score"] == rel["score"]
    assert "präzisiert das Gericht eine Regel" in tri["explanation_de"] and "8C_9/2025" in tri["explanation_fr"]
    keys = {c["key"]: c for c in tri["signals"]}
    assert keys["is_uv"]["weight"] > 0 and keys["v_applied"]["weight"] < 0 and "closest_pick" in keys
    pinned, _ = core.score_row(r, {"prod": m}, "rel-test", {"relevant": 0, "score": None})
    assert pinned["score"] <= 5 and pinned["band"] == "low"


def test_outside_row_says_why():
    from suva.relevance import core
    t = core.outside_row({"id": "y", "case_number": "1C_5/2025", "chamber": "1C", "subject_area": "Baurecht"}, "rel-test", None)
    assert t["score"] == 0 and t["band"] == "low" and "1C" in t["explanation_de"] and "outside the gate" in t["model"]
