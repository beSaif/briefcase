"""Relevance pack stage (`suva relevance`): a second relevance score next to the triage stage, shown with a toggle.

Pipeline per gated ruling (gate.py: 8C/9C, UV/MV or IV, decided on the merits)
  1. cards.card      Apertus legal-point card: what the court decided and HOW (court_action, review, rule stated ...)
  2. match.evidence  bge-m3 passage matching to Suva's picks: the 2 closest picks and the matching considerations
  3. judge.judge     Apertus judge: the ruling vs those picks + Suva's own summaries -> verdict, own legal point, reason
  4. score.Fitted    logistic regression on rules + card fields + judge verdict -> P(Suva picks it); list = rule flag
                     or score >= cut-off
Coverage: the labelled train rulings (decided 2025 Q4 / 2026 Q1) and both Q2 pools (the published pool is fully
covered by the train and decided pools).
Held out like the triage stage: a 2025 Q4 ruling is scored by the model fitted on 2026 Q1 and vice versa; Q2 rulings
by the model fitted on both. Passage-matching anchors are time-honest too: train rulings see the picks decided before
2026 (and never themselves), Q2 rulings see every pick.
Artifacts (card, judge answer, evidence) are kept in the relevance row, so re-scoring needs no LLM call and no torch.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

from .. import config, llm, store
from . import cards as K, gate, judge as J, match as M, score as S

QUARTERS = ("2025 Q4", "2026 Q1")
WINDOW = ("2025-10-01", "2026-03-31")
TEST_POOL = "q2-2026-decided"
MODEL_VERSION = "relevance-v1"
MODEL_PATH = config.VAR_DIR / "relevance_model.json"
EVAL_PATH = config.RESULTS_DIR / "relevance_eval.json"
CSV_PATH = config.RESULTS_DIR / "predictions_q2_2026_relevance.csv"
RESULTS_PATH = config.RESULTS_DIR / "relevance.jsonl"


# ====================================================================== which rulings
def gated(c, pools: list[str], limit: int | None) -> dict[str, dict]:
    """id -> {d: decisions row, g: gate facts, quarter, y} for the covered rulings of the given pools."""
    out = {}
    for pool in pools:
        sql = "SELECT d.* FROM decisions d JOIN decision_pools p ON p.id = d.id AND p.pool = ?"
        args = [pool]
        if pool == "train":
            sql += " WHERE d.decision_date BETWEEN ? AND ?"
            args += list(WINDOW)
        n = 0
        for d in store.rows(c, sql + " ORDER BY d.decision_date DESC, d.case_number", args):
            g = gate.check(d)
            if not g or d["id"] in out:
                continue
            out[d["id"]] = {"d": d, "g": g, "quarter": gate.quarter(d["decision_date"])}
            n += 1
            if limit and n >= limit:
                break
    labelled = {r["decision_id"] for r in store.rows(c, "SELECT decision_id FROM labels WHERE decision_id IS NOT NULL")}
    for r in out.values():
        r["y"] = r["d"]["id"] in labelled if r["quarter"] in QUARTERS else None
    return out


def picks(c) -> list[dict]:
    """Every ruling Suva picked: its complete Q4/Q1 lists and its example summaries (from Q3 2025)."""
    return store.rows(c, "SELECT d.* FROM decisions d WHERE d.id IN (SELECT decision_id FROM labels WHERE decision_id IS NOT NULL "
                         "UNION SELECT decision_id FROM examples WHERE decision_id IS NOT NULL)")


def summaries(c) -> dict:
    out = {}
    for r in store.rows(c, "SELECT case_number, text_de, text_fr FROM examples"):
        for lang in ("de", "fr"):
            if r[f"text_{lang}"] and len(r[f"text_{lang}"].strip()) > 50:
                out[(r["case_number"], lang)] = r[f"text_{lang}"].strip()
    return out


# ====================================================================== artifacts
def load_artifacts(c, rows: dict, seed: Path | None, force: bool) -> None:
    """Attach card / judge / evidence: from the stored relevance row, else from a relevance-pack output folder."""
    if not force:
        for r in store.rows(c, "SELECT id, card, judge, evidence FROM relevance"):
            if r["id"] in rows:
                for k in ("card", "judge", "evidence"):
                    if r[k]:
                        rows[r["id"]].setdefault(k, json.loads(r[k]))
    if not seed:
        return
    by_case = {r["d"]["case_number"]: r for r in rows.values()}
    for split in ("train", "test"):
        f = seed / f"cards_{split}.jsonl"
        for line in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
            x = json.loads(line)
            if x["case_number"] in by_case and x.get("card"):
                by_case[x["case_number"]].setdefault("card", x["card"])
        f = seed / f"judge_{split}.jsonl"
        for line in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
            x = json.loads(line)
            o = x.get("output") or {}
            if x["case_number"] in by_case and (o.get("verdict") or o.get("own_legal_point_bool") is not None):
                # a partly parsed answer still counts (as in the analysis that fitted the model)
                by_case[x["case_number"]].setdefault("judge", o)
        f = seed / f"evidence_{split}.json"
        for cn, ev in (json.loads(f.read_text(encoding="utf-8")).items() if f.exists() else []):
            if cn in by_case and ev:
                by_case[cn].setdefault("evidence", ev)


def run_cards(rows: dict, use_llm: bool) -> None:
    todo = [r for r in rows.values() if "card" not in r]
    if not todo:
        return
    t = time.time()
    res = llm.pmap(lambda r: K.card(r["d"], cache_only=not use_llm), todo, progress="card")
    for r, x in zip(todo, res):
        r["card"] = None if isinstance(x, Exception) else x
    print(f"[card] {len(todo)} rulings in {time.time() - t:.0f}s  usage={llm.usage}", flush=True)


def run_match(c, rows: dict) -> None:
    """Evidence for every scoring group that has a ruling without evidence (CSLS is relative to the whole group)."""
    groups = {}
    for r in rows.values():
        groups.setdefault(r["quarter"] if r["quarter"] in QUARTERS else "test", []).append(r)
    todo = {k: g for k, g in groups.items() if any("evidence" not in r for r in g)}
    if not todo:
        return
    if not M.available():
        print("[match] skipped: passage matching needs `uv sync --extra relevance` (torch + sentence-transformers); "
              f"{sum(len(g) for g in todo.values())} rulings keep no evidence", file=sys.stderr)
        return
    pk = picks(c)
    t = time.time()
    for key, group in todo.items():
        anchors = [d for d in pk if key == "test" or (d["decision_date"] or "") < "2026-01-01"]
        docs = {d["case_number"]: d for d in anchors}
        docs.update({r["d"]["case_number"]: r["d"] for r in group})
        prow = [p for d in docs.values() for p in M.passage_rows(d)]
        ev = M.evidence(prow, [[r["d"]["case_number"] for r in group]], sorted({d["case_number"] for d in anchors}))
        for r in group:
            r["evidence"] = ev.get(r["d"]["case_number"]) or []
        print(f"[match] {key}: {len(group)} rulings vs {len(anchors)} picks", flush=True)
    print(f"[match] done in {time.time() - t:.0f}s", flush=True)


def run_judge(c, rows: dict, use_llm: bool) -> None:
    todo = [r for r in rows.values() if "judge" not in r and r.get("evidence")]
    if not todo:
        return
    summ = summaries(c)
    t = time.time()
    res = llm.pmap(lambda r: J.judge(r["d"], r["evidence"], summ, cache_only=not use_llm), todo, progress="judge")
    for r, x in zip(todo, res):
        r["judge"] = None if isinstance(x, Exception) else x
    print(f"[judge] {len(todo)} rulings in {time.time() - t:.0f}s  usage={llm.usage}", flush=True)


# ====================================================================== scoring
def score_all(rows: dict) -> dict:
    for r in rows.values():
        r["case_number"] = r["d"]["case_number"]
        r["x"] = S.features(r["g"]["area"], r["g"]["outcome"], r.get("card"), r.get("judge"))
    lab = [r for r in rows.values() if r["y"] is not None]
    fits = {}
    if {r["quarter"] for r in lab} >= set(QUARTERS):
        fits = {"2025 Q4": S.Fitted([r for r in lab if r["quarter"] == "2026 Q1"]),
                "2026 Q1": S.Fitted([r for r in lab if r["quarter"] == "2025 Q4"]), "all": S.Fitted(lab)}
    elif lab:
        fits = {"all": S.Fitted(lab)}
    for key, fit in fits.items():
        group = [r for r in rows.values() if (r["quarter"] == key) or (key == "all" and (r["quarter"] not in QUARTERS
                                                                                        or len(fits) == 1))]
        if not group:
            continue
        p = fit.proba(group)
        for r, pi in zip(group, p):
            r["score"] = round(100.0 * float(pi), 2)
            r["in_list"] = S.rule_flag(r["x"]) or pi >= fit.cut
            r["fit"] = "held out (fitted on the other labelled quarter)" if key in QUARTERS else "fitted on both labelled quarters"
    return fits


def write(c, rows: dict) -> int:
    n = 0
    for r in rows.values():
        if "score" not in r:
            continue
        card, jd, ev = r.get("card") or {}, r.get("judge") or {}, r.get("evidence") or []
        top = ev[0] if ev else {}
        ids = store.rows(c, "SELECT id FROM decisions WHERE case_number=? ORDER BY decision_date", (top.get("anchor"),)) if top else []
        parts = [p for p, ok in (("card", r.get("card")), ("judge", r.get("judge")), ("evidence", ev)) if not ok]
        store.upsert_relevance(c, {
            "id": r["d"]["id"], "score": r["score"], "band": S.band(r["score"], r["in_list"]), "in_list": int(r["in_list"]),
            "area": r["g"]["area"], "outcome": r["g"]["outcome"], "verdict": jd.get("verdict"),
            "own_legal_point": None if not jd else int(bool(jd.get("own_legal_point_bool"))),
            "court_action": card.get("court_action"), "standard_of_review": card.get("standard_of_review"),
            "legal_question": card.get("legal_question"), "rule_stated": card.get("rule_stated"), "judge_reason": jd.get("reason"),
            "closest_pick": top.get("anchor"), "closest_pick_id": ids[-1]["id"] if ids else None,
            "query_passage": (top.get("query_passage") or {}).get("label"),
            "anchor_passage": (top.get("anchor_passage") or {}).get("label"),
            "card": r.get("card"), "judge": r.get("judge"), "evidence": ev[:J.REFS],
            "model": f"{MODEL_VERSION} {r['fit']} | {K.VERSION} + {J.VERSION}" + (f" | missing: {', '.join(parts)}" if parts else ""),
        }, commit=False)
        n += 1
    c.commit()
    return n


def export(c) -> None:
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        for r in store.rows(c, "SELECT * FROM relevance ORDER BY 1"):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_csv(c) -> None:
    rs = store.rows(c, "SELECT d.case_number, d.decision_date, d.subject_area, r.* FROM relevance r JOIN decision_pools p "
                       "ON p.id = r.id AND p.pool = ? JOIN decisions d ON d.id = r.id", (TEST_POOL,))
    rs.sort(key=lambda r: (-(r["score"] or 0), r["decision_date"] or "", r["case_number"]))
    cols = ["rank", "case_number", "decision_date", "subject_area", "area", "score", "band", "in_list", "verdict",
            "court_action", "standard_of_review", "closest_pick", "query_passage", "legal_question", "judge_reason", "id"]
    with open(CSV_PATH, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for i, r in enumerate(rs, 1):
            w.writerow({**r, "rank": i})


# ====================================================================== evaluation
def evaluate(c, rows: dict, fits: dict) -> dict:
    """Held-out quality on the labelled quarters, next to the triage stage's held-out scores on the same rulings."""
    import numpy as np
    tri = {r["id"]: r["score"] for r in store.rows(c, "SELECT id, score FROM triage")}
    out = {"generated": store.now(), "model": MODEL_VERSION, "fits": {k: f.describe() for k, f in fits.items()}, "held_out": {}}
    for q in QUARTERS:
        g = [r for r in rows.values() if r["quarter"] == q and "score" in r]
        if not g:
            continue
        y = np.array([r["y"] for r in g], bool)
        uv = np.array([r["g"]["area"] == "UV/MV" for r in g])
        res = {}
        for name, s, flag in (("relevance", [r["score"] for r in g], [r["in_list"] for r in g]),
                              ("triage", [tri.get(r["d"]["id"]) or 0 for r in g], [(tri.get(r["d"]["id"]) or 0) >= 10 for r in g])):
            s = np.array(s, float)
            m = S.f2(flag, y)
            res[name] = {"auc": S.auc(s, y), "auc_uv": S.auc(s[uv], y[uv]), "auc_iv": S.auc(s[~uv], y[~uv]),
                         "top30": int(y[np.argsort(-s, kind="stable")[:30]].sum()), "list_f2": round(m["f2"], 4),
                         "list_recall": round(m["recall"], 4), "list_flagged": m["flagged"]}
        out["held_out"][q] = {"n": len(g), "positives": int(y.sum()), **res}
    q2 = [r for r in rows.values() if r["quarter"] not in QUARTERS and "score" in r]
    out["q2"] = {"n": len(q2), "in_list": sum(1 for r in q2 if r["in_list"]),
                 "verdicts": {v: sum(1 for r in q2 if (r.get("judge") or {}).get("verdict") == v) for v in S.VERDICTS}}
    EVAL_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


# ====================================================================== entry point
def run(c, pools: list[str], limit: int | None = None, use_llm: bool = True, seed: Path | None = None,
        force: bool = False, write_results: bool = True) -> dict:
    rows = gated(c, pools, limit)
    print(f"[relevance] {len(rows)} gated rulings in {', '.join(pools)}", flush=True)
    load_artifacts(c, rows, seed, force)
    have = {k: sum(1 for r in rows.values() if r.get(k)) for k in ("card", "evidence", "judge")}
    print(f"[relevance] reused: cards {have['card']}, evidence {have['evidence']}, judge {have['judge']}", flush=True)
    run_cards(rows, use_llm)
    run_match(c, rows)
    run_judge(c, rows, use_llm)
    fits = score_all(rows)
    if "all" in fits:
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        MODEL_PATH.write_text(json.dumps({"version": MODEL_VERSION, **fits["all"].describe()}, indent=1), encoding="utf-8")
    n = write(c, rows)
    ev = evaluate(c, rows, fits) if not limit else {}
    if write_results and not limit:
        export(c)
        write_csv(c)
    print(f"[relevance] {n} rows written", flush=True)
    return ev


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="suva relevance", description="Relevance pack: rules + legal-point card + grounded judge.")
    ap.add_argument("--pool", action="append", choices=list(config.POOLS),
                    help="pool(s) to score (repeatable; default: train, q2-2026-decided, q2-2026)")
    ap.add_argument("--limit", type=int, help="at most N gated rulings per pool (testing; results/ is not written)")
    ap.add_argument("--no-llm", action="store_true", help="no Apertus calls: reuse stored or cached cards and judge answers")
    ap.add_argument("--seed-from", type=Path, help="reuse cards / evidence / judge from a relevance-pack output folder "
                                                   "(e.g. analysis/relevance_pack/output)")
    ap.add_argument("--force", action="store_true", help="ignore the artifacts stored in the relevance table")
    a = ap.parse_args(argv)
    c = store.connect()
    pools = a.pool or ["train", TEST_POOL, "q2-2026"]
    if "train" not in pools:
        print("[relevance] note: the model is fitted on the labelled train rulings; adding the train pool", flush=True)
        pools = ["train"] + pools
    ev = run(c, pools, a.limit, use_llm=not a.no_llm, seed=a.seed_from, force=a.force)
    for q, v in (ev.get("held_out") or {}).items():
        r, t = v["relevance"], v["triage"]
        print(f"  {q} held out ({v['positives']} picks): relevance AUC-UV {r['auc_uv']:.3f}  top30 {r['top30']}  "
              f"list F2 {r['list_f2']:.3f} | triage AUC-UV {t['auc_uv']:.3f}  top30 {t['top30']}  list F2 {t['list_f2']:.3f}")
    if ev.get("q2"):
        print(f"  Q2: {ev['q2']['in_list']} of {ev['q2']['n']} on the list")
    return 0
