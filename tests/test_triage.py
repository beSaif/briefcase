"""Triage: deterministic features on real decisions, and score_decision reproducing the snapshot offline."""
from __future__ import annotations

import pytest
from conftest import REAL_VAR, snapshot_rows

from suva import store
from suva.triage import core, features as F


def _row(c, did):
    return store.row(c, "SELECT * FROM decisions WHERE id=?", (did,))


def test_features_accident_judgement(small_db):
    f = F.extract(_row(small_db, "08-04-2026-8C_137-2025"))
    assert f["area"] == "uv" and f["lang"] == "fr"
    assert f["substantive"] and F.is_candidate(f)
    x = F.model_vector(f)
    assert list(x) == list(F.MODEL_FEATURES) and x["area_uv"] == 1.0


def test_features_other_area(small_db):
    f = F.extract(_row(small_db, "04-05-2026-8C_642-2025"))
    assert f["area"] not in ("uv", "mv") and not f["uv_party"]
    assert F.model_vector(f)["area_uv"] == 0.0


@pytest.mark.parametrize("did", ["08-04-2026-8C_137-2025", "04-05-2026-8C_642-2025", "01-12-2025-8C_275-2025"])
def test_score_decision_reproduces_snapshot(small_db, monkeypatch, did):
    """The score does not depend on the LLM, so it is reproducible offline from the fitted model bundle.
    The Apertus reading (explanation only) is stubbed out to fail, as it would without a key."""
    bundle = REAL_VAR / "triage_model.json"
    if not bundle.exists():
        pytest.skip("no fitted triage model in var/ (written by `suva triage` / `suva run`)")
    snap = {r["id"]: r for r in snapshot_rows("triage")}
    if did not in snap:
        pytest.skip("results/triage.jsonl not exported yet")
    monkeypatch.setattr(core, "MODEL_PATH", bundle)
    if core.load_bundle() is None:
        pytest.skip("var/triage_model.json is from another model version")
    sig = core.load_bundle()[2]
    if not snap[did]["model"].endswith(sig):
        pytest.skip("snapshot was scored by a different model than var/triage_model.json")

    def no_llm(d):
        raise RuntimeError("no LLM in tests")
    monkeypatch.setattr(core.assess, "assess", no_llm)
    r = core.score_decision(small_db, did, force=True)
    assert r["score"] == pytest.approx(snap[did]["score"], abs=0.01)
    assert r["band"] == snap[did]["band"]
    assert r["explanation_de"] and r["explanation_fr"] and isinstance(r["signals"], list)


def _real_bundle(monkeypatch):
    bundle = REAL_VAR / "triage_model.json"
    if not bundle.exists():
        pytest.skip("no fitted triage model in var/ (suva triage --fit-only)")
    monkeypatch.setattr(core, "MODEL_PATH", bundle)
    if core.load_bundle() is None:
        pytest.skip("var/triage_model.json is from another model version")


@pytest.mark.parametrize("did", ["08-04-2026-8C_137-2025", "04-05-2026-8C_642-2025", "01-12-2025-8C_275-2025"])
def test_breakdown_adds_up_to_the_stored_score(small_db, monkeypatch, did):
    """The decision view's 'how we got this score': intercept + factor weights = logit, and the score recomputed
    from that logit is the stored one, by the same model (prod / out-of-fold) that wrote the row."""
    _real_bundle(monkeypatch)
    row = store.row(small_db, "SELECT score, model FROM triage WHERE id=?", (did,))
    if not row or not row["model"].endswith(core.load_bundle()[2]):
        pytest.skip("snapshot was scored by a different model than var/triage_model.json")
    b = core.breakdown(small_db, did)
    assert b["available"] and b["matches"]
    assert b["intercept"] + sum(f["weight"] for f in b["factors"]) == pytest.approx(b["logit"], abs=0.01)
    assert core.to_score(b["logit"], {"t": b["cut"]}) == pytest.approx(row["score"], abs=0.01)
    assert f" {b['model']['key']}" in row["model"]
    assert {f["key"] for f in b["factors"]} == set(F.MODEL_FEATURES)
    weights = [abs(f["weight"]) for f in b["factors"]]
    assert weights == sorted(weights, reverse=True)


def test_breakdown_without_model(small_db, monkeypatch, tmp_path):
    monkeypatch.setattr(core, "MODEL_PATH", tmp_path / "missing.json")
    did = "08-04-2026-8C_137-2025"
    has_row = store.row(small_db, "SELECT 1 FROM triage WHERE id=?", (did,))
    assert core.breakdown(small_db, did) == {"available": False, "reason": "no_model" if has_row else "not_scored"}


def test_track_record_counts_held_out_rows_only(small_db):
    tk = core.track_record(small_db)
    assert sum(b["n"] for b in tk["bins"]) == tk["n"] and sum(b["listed"] for b in tk["bins"]) == tk["listed"]
    # only 8C_275/2025 is a train-pool decision of a labelled quarter in the small DB
    assert tk["n"] <= 1
