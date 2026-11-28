"""Relevance scoring (`suva relevance`): the score behind every list, band, export and summary queue in Briefcase.

Pipeline per ruling
  0. gate.check      8C/9C, accident/military (UV/MV) or disability (IV), decided on the merits. Rulings outside the
                     gate get score 0 with the reason (Suva never collected such rulings).
  1. cards.card      Apertus legal-point card: what the court decided and HOW (court_action, standard of review ...)
  2. match.evidence  bge-m3 passage matching to the rulings Suva picked: the 2 closest picks + matching considerations
  3. judge.judge     Apertus judge: the ruling vs those picks + Suva's own summaries -> verdict, own legal point, reason
  4. score           logistic regression on rules + card fields + judge verdict -> p = P(Suva picks it), score = 100 p.
                     On the list = rule flag (UV/MV, or IV not dismissed) or p >= the model's cut-off.

Leakage rules (time-honest)
  * labelled rulings are scored by a model fitted on the OTHER labelled quarter: 2025 Q4 by the 2026 Q1 list and
    vice versa (model keys oof_q4 / oof_q1); everything else by the model fitted on both (prod);
  * passage-matching anchors: a labelled ruling only sees picks decided before its quarter (Q4 2025: the Q3 2025
    example summaries; Q1 2026: picks before 2026); Q3 2025 and Q2 2026 rulings see every pick except themselves;
  * expert overrides join the fits as labelled rows (weight 3) and pin the overridden ruling's own score.
Card, judge answer and evidence are kept in the relevance table (with their anchor policy), so re-scoring needs no
LLM call and no torch. The score is written to the triage table, which the whole app reads.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import time
from pathlib import Path

from .. import config, llm, store
from . import cards as K, explain as E, gate, judge as J, match as M, score as S

QUARTERS = ("2025 Q4", "2026 Q1")
OOF = {"2025 Q4": "oof_q4", "2026 Q1": "oof_q1"}          # model that scores the quarter (fitted on the other one)
ANCHORS_BEFORE = {"2025 Q4": "2025-10-01", "2026 Q1": "2026-01-01"}
POOLS = ("train", "q2-2026-decided", "q2-2026")
MODEL_VERSION = "relevance-v2"
OVERRIDE_WEIGHT = 3.0
BAND_HIGH = S.BAND_HIGH
TRACK_BINS = (0.0, 10.0, BAND_HIGH, 80.0, 100.01)
MODEL_PATH = config.VAR_DIR / "relevance_model.json"
EVAL_PATH = config.RESULTS_DIR / "relevance_eval.json"
CSV_PATHS = {"q2-2026-decided": config.RESULTS_DIR / "predictions_q2_2026.csv",
             "q2-2026": config.RESULTS_DIR / "predictions_q2_2026_published.csv"}
HELD = {"oof_q4": ("Zurückgehalten: bewertet von einem Modell, das die Q4-2025-Liste der Suva nie gesehen hat.",
                   "Hors échantillon : évalué par un modèle qui n'a jamais vu la liste Q4 2025 de la Suva."),
        "oof_q1": ("Zurückgehalten: bewertet von einem Modell, das die Q1-2026-Liste der Suva nie gesehen hat.",
                   "Hors échantillon : évalué par un modèle qui n'a jamais vu la liste Q1 2026 de la Suva.")}


def anchor_policy(quarter: str | None) -> str:
    return f"before:{ANCHORS_BEFORE[quarter]}" if quarter in ANCHORS_BEFORE else "all"


def model_key(quarter: str | None) -> str:
    return OOF.get(quarter, "prod")


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


# ====================================================================== which rulings
def gated(c, pools=POOLS) -> dict[str, dict]:
    """id -> {d, g, quarter, policy, y} for every gated ruling of the given pools."""
    out = {}
    for pool in pools:
        for d in store.rows(c, "SELECT d.* FROM decisions d JOIN decision_pools p ON p.id = d.id AND p.pool = ?", (pool,)):
            g = gate.check(d)
            if g and d["id"] not in out:
                q = gate.quarter(d["decision_date"])
                out[d["id"]] = {"d": d, "g": g, "quarter": q, "policy": anchor_policy(q), "case_number": d["case_number"]}
    labelled = {r["decision_id"] for r in store.rows(c, "SELECT decision_id FROM labels WHERE decision_id IS NOT NULL")}
    for r in out.values():
        r["y"] = (r["d"]["id"] in labelled) if r["quarter"] in QUARTERS else None
    return out


PICKS_SQL = ("SELECT d.* FROM decisions d WHERE d.id IN (SELECT decision_id FROM labels WHERE decision_id IS NOT NULL "
             "UNION SELECT decision_id FROM examples WHERE decision_id IS NOT NULL)")


def picks(c) -> list[dict]:
    """Every ruling Suva picked: its complete Q4/Q1 lists and its example summaries (from Q3 2025)."""
    return store.rows(c, PICKS_SQL)


def summaries(c) -> dict:
    out = {}
    for r in store.rows(c, "SELECT case_number, text_de, text_fr FROM examples"):
        for lang in ("de", "fr"):
            if r[f"text_{lang}"] and len(r[f"text_{lang}"].strip()) > 50:
                out[(r["case_number"], lang)] = r[f"text_{lang}"].strip()
    return out


def overrides(c) -> dict[str, dict]:
    return {r["id"]: r for r in store.rows(c, "SELECT * FROM overrides WHERE relevant IS NOT NULL")}


# ====================================================================== artifacts
def load_artifacts(c, rows: dict, seed: Path | None, force: bool) -> None:
    """Card (always reusable); evidence + judge only under the same anchor policy. From the stored relevance rows,
    else from a relevance-pack output folder (its train evidence used anchors before 2026, its test evidence all)."""
    if not force:
        for r in store.rows(c, "SELECT id, card, judge, evidence, anchors FROM relevance"):
            x = rows.get(r["id"])
            if not x:
                continue
            if r["card"] and json.loads(r["card"]):
                x.setdefault("card", json.loads(r["card"]))
            # rows from before the anchors column were built by the relevance pack: train rulings against the picks
            # decided before 2026, Q2 rulings against all picks
            stored = r["anchors"] or ("before:2026-01-01" if x["quarter"] in QUARTERS else "all")
            if stored == x["policy"]:
                for k in ("judge", "evidence"):
                    if r[k] and json.loads(r[k]):
                        x.setdefault(k, json.loads(r[k]))
    if not seed:
        return
    by_case = {r["case_number"]: r for r in rows.values()}
    for split, policy in (("train", "before:2026-01-01"), ("test", "all")):
        f = seed / f"cards_{split}.jsonl"
        for line in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
            x = json.loads(line)
            if x["case_number"] in by_case and x.get("card"):
                by_case[x["case_number"]].setdefault("card", x["card"])
        f = seed / f"evidence_{split}.json"
        for cn, ev in (json.loads(f.read_text(encoding="utf-8")).items() if f.exists() else []):
            if cn in by_case and ev and by_case[cn]["policy"] == policy:
                by_case[cn].setdefault("evidence", ev)
        f = seed / f"judge_{split}.jsonl"
        for line in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
            x = json.loads(line)
            o, r = x.get("output") or {}, by_case.get(x["case_number"])
            # a partly parsed answer still counts (as in the analysis that fitted the model)
            if r and r["policy"] == policy and "evidence" in r and (o.get("verdict") or o.get("own_legal_point_bool") is not None):
                r.setdefault("judge", o)


def run_cards(rows: dict, use_llm: bool) -> None:
    todo = [r for r in rows.values() if not r.get("card")]
    if not todo:
        return
    t = time.time()
    res = llm.pmap(lambda r: K.card(r["d"], cache_only=not use_llm), todo, progress="card")
    for r, x in zip(todo, res):
        r["card"] = None if isinstance(x, Exception) else x
    print(f"[card] {len(todo)} rulings in {time.time() - t:.0f}s  usage={llm.usage}", flush=True)


def run_match(c, rows: dict) -> None:
    """Evidence for every scoring group with a ruling that has none (CSLS is relative to the whole group)."""
    groups = {}
    for r in rows.values():
        key = (r["quarter"] if r["quarter"] in QUARTERS or r["quarter"] == "2025 Q3" else "new", r["policy"])
        groups.setdefault(key, []).append(r)
    todo = {k: g for k, g in groups.items() if any("evidence" not in r for r in g)}
    if not todo:
        return
    if not M.available():
        print("[match] skipped: passage matching needs `uv sync --extra relevance` (torch + sentence-transformers); "
              f"{sum(len(g) for g in todo.values())} rulings keep no evidence", file=sys.stderr)
        return
    pk = picks(c)
    t = time.time()
    for (key, policy), group in todo.items():
        cut = policy.split(":", 1)[1] if policy.startswith("before:") else None
        anchors = [d for d in pk if cut is None or (d["decision_date"] or "") < cut]
        if not anchors:
            continue
        docs = {d["case_number"]: d for d in anchors}
        docs.update({r["case_number"]: r["d"] for r in group})
        ev = M.evidence([p for d in docs.values() for p in M.passage_rows(d)], [[r["case_number"] for r in group]],
                        sorted({d["case_number"] for d in anchors}))
        for r in group:
            r["evidence"] = ev.get(r["case_number"]) or []
            r.pop("judge", None)  # a judge answer belongs to its evidence
        print(f"[match] {key}: {len(group)} rulings vs {len(anchors)} picks ({policy})", flush=True)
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


# ====================================================================== fitting
def fit_models(rows: dict, ovr: dict) -> dict[str, S.Fitted]:
    """oof_q4 (fitted on the Q1 list), oof_q1 (on Q4), prod (both); overrides join as labelled rows with weight 3."""
    for r in rows.values():
        r["x"] = S.features(r["g"]["area"], r["g"]["outcome"], r.get("card"), r.get("judge"))
    lab = {q: [r for r in rows.values() if r["quarter"] == q and r["y"] is not None] for q in QUARTERS}
    if not all(lab.values()):
        return {}
    extra = [{**r, "y": bool(ovr[r["d"]["id"]]["relevant"]), "w": OVERRIDE_WEIGHT} for r in rows.values() if r["d"]["id"] in ovr]
    over = {r["d"]["id"] for r in extra}

    def train(qs):
        base = [r for q in qs for r in lab[q] if r["d"]["id"] not in over]
        return base + [r for r in extra if r["quarter"] not in OOF or r["quarter"] in qs]
    return {"oof_q4": S.Fitted(train(["2026 Q1"]), ["2026 Q1"]), "oof_q1": S.Fitted(train(["2025 Q4"]), ["2025 Q4"]),
            "prod": S.Fitted(train(list(QUARTERS)), list(QUARTERS))}


def save_models(fits: dict[str, S.Fitted]) -> str:
    models = {k: f.lin.to_json() for k, f in fits.items()}
    sig = "rel-" + hashlib.sha1(json.dumps(models, sort_keys=True).encode()).hexdigest()[:8]
    doc = {"version": MODEL_VERSION, "created": store.now(), "signature": sig, "models": models}
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    MODEL_PATH.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return sig


def load_models() -> tuple[dict[str, S.Linear], dict] | None:
    for path in (MODEL_PATH, config.RESULTS_DIR / MODEL_PATH.name):  # a fresh clone has the committed copy
        if path.exists():
            doc = json.loads(path.read_text(encoding="utf-8"))
            return {k: S.Linear.from_json(v) for k, v in doc["models"].items()}, doc
    return None


# ====================================================================== scoring one ruling
def pin(score: float, ov: dict | None) -> float:
    """An expert verdict pins the ruling's own score: relevant -> at least 90, not relevant -> at most 5."""
    if not ov:
        return score
    if ov.get("score") is not None:
        return float(ov["score"])
    return max(score, 90.0) if ov["relevant"] else min(score, 5.0)


def score_row(r: dict, models: dict[str, S.Linear], sig: str, ov: dict | None) -> tuple[dict, dict]:
    """(relevance row, triage row) for one gated ruling with its artifacts."""
    key = model_key(r["quarter"])
    m = models[key]
    x = S.features(r["g"]["area"], r["g"]["outcome"], r.get("card"), r.get("judge"))
    p = m.proba(x)
    in_list = S.rule_flag(x) or p >= m.cut
    raw = round(100.0 * p, 2)
    score = pin(raw, ov)
    if ov:
        in_list = bool(ov["relevant"])
    band = S.band(score, in_list)
    card, jd, ev = r.get("card") or {}, r.get("judge") or {}, r.get("evidence") or []
    held = HELD.get(key)
    top = ev[0] if ev else {}
    missing = [k for k, v in (("card", r.get("card")), ("judge", r.get("judge")), ("evidence", ev)) if not v]
    model = (f"{MODEL_VERSION} {key}" + (f" (missing: {', '.join(missing)})" if missing else "")
             + (" + expert override" if ov else "") + f" | {sig}")
    rel = {"id": r["d"]["id"], "score": score, "band": band, "in_list": int(in_list), "area": r["g"]["area"],
           "outcome": r["g"]["outcome"], "verdict": jd.get("verdict"),
           "own_legal_point": None if not jd else int(bool(jd.get("own_legal_point_bool"))),
           "court_action": card.get("court_action"), "standard_of_review": card.get("standard_of_review"),
           "legal_question": card.get("legal_question"), "rule_stated": card.get("rule_stated"), "judge_reason": jd.get("reason"),
           "closest_pick": top.get("anchor"), "closest_pick_id": r.get("pick_id"),
           "query_passage": (top.get("query_passage") or {}).get("label"), "anchor_passage": (top.get("anchor_passage") or {}).get("label"),
           "card": r.get("card"), "judge": r.get("judge"), "evidence": ev[:J.REFS], "anchors": r["policy"], "model": model}
    tri = {"id": r["d"]["id"], "score": score, "band": band, "rule_score": raw, "llm_score": None,
           "explanation_de": E.explanation(r["d"], r["g"], card, jd, ev, score, band, "de", held and held[0]),
           "explanation_fr": E.explanation(r["d"], r["g"], card, jd, ev, score, band, "fr", held and held[1]),
           "signals": E.chips(x, m.contributions(x), card, jd, ev, ov), "model": model}
    return rel, tri


def outside_row(d: dict, sig: str, ov: dict | None) -> dict:
    reason = gate.why_outside(d)
    score = pin(0.0, ov)
    band = ("high" if score >= BAND_HIGH else "medium") if ov and ov["relevant"] else "low"
    sig_chips = [{"key": "outside_gate", "label_de": "Ausserhalb des Relevanz-Filters", "label_fr": "Hors du filtre de pertinence",
                  "weight": None, "value": True}]
    if ov:
        sig_chips = E.chips({}, {}, None, None, None, ov)[:1] + sig_chips
    return {"id": d["id"], "score": score, "band": band, "rule_score": 0.0, "llm_score": None,
            "explanation_de": E.outside_explanation(d, reason, "de"), "explanation_fr": E.outside_explanation(d, reason, "fr"),
            "signals": sig_chips, "model": f"{MODEL_VERSION} outside the gate" + (" + expert override" if ov else "") + f" | {sig}"}


def write_triage(c, t: dict) -> None:
    store.upsert_triage(c, t["id"], score=t["score"], band=t["band"], rule_score=t["rule_score"], llm_score=t["llm_score"],
                        explanation_de=t["explanation_de"], explanation_fr=t["explanation_fr"], signals=t["signals"],
                        model=t["model"], commit=False)


def pick_ids(c) -> dict[str, str]:
    return {r["case_number"]: r["id"] for r in store.rows(c, PICKS_SQL.replace("d.*", "d.id, d.case_number"))}


# ====================================================================== batch run
def run(c, use_llm: bool = True, seed: Path | None = None, force: bool = False, write_results: bool = True) -> dict:
    rows = gated(c)
    print(f"[relevance] {len(rows)} gated rulings in {', '.join(POOLS)}", flush=True)
    load_artifacts(c, rows, seed, force)
    have = {k: sum(1 for r in rows.values() if r.get(k)) for k in ("card", "evidence", "judge")}
    print(f"[relevance] reused: cards {have['card']}, evidence {have['evidence']}, judge {have['judge']}", flush=True)
    run_cards(rows, use_llm)
    run_match(c, rows)
    run_judge(c, rows, use_llm)
    ovr = overrides(c)
    fits = fit_models(rows, ovr)
    if not fits:
        print("[relevance] no labelled quarters in the DB: nothing to fit", file=sys.stderr)
        return {}
    sig = save_models(fits)
    models = {k: f.lin for k, f in fits.items()}
    pids = pick_ids(c)
    for r in rows.values():
        ev = r.get("evidence") or []
        r["pick_id"] = pids.get(ev[0]["anchor"]) if ev else None
        rel, tri = score_row(r, models, sig, ovr.get(r["d"]["id"]))
        r["score"], r["in_list"] = rel["score"], bool(rel["in_list"])
        store.upsert_relevance(c, rel, commit=False)
        write_triage(c, tri)
    n_out = 0
    for d in store.rows(c, "SELECT * FROM decisions"):
        if d["id"] not in rows:
            write_triage(c, outside_row(d, sig, ovr.get(d["id"])))
            n_out += 1
    c.commit()
    print(f"[relevance] {len(rows)} gated rulings scored, {n_out} outside the gate (score 0)  model {sig}", flush=True)
    ev = evaluate(rows, fits)
    if write_results:
        export(c)
    return ev


# ====================================================================== outputs
def export(c) -> None:
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    for t in ("triage", "relevance"):
        with open(config.RESULTS_DIR / f"{t}.jsonl", "w", encoding="utf-8") as f:
            for r in store.rows(c, f"SELECT * FROM {t} ORDER BY 1"):
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if MODEL_PATH.exists():
        (config.RESULTS_DIR / MODEL_PATH.name).write_text(MODEL_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    for pool, path in CSV_PATHS.items():
        rs = store.rows(c, "SELECT d.*, t.score, t.band, t.rule_score, t.explanation_de FROM decision_pools p JOIN decisions d "
                           "ON d.id = p.id JOIN triage t ON t.id = d.id WHERE p.pool = ?", (pool,))
        rs.sort(key=lambda r: r["case_number"] or "")
        rs.sort(key=lambda r: r["decision_date"] or "", reverse=True)
        rs.sort(key=lambda r: (-(r["score"] or 0), -(r["rule_score"] or 0)))  # same order as the UI (api.app.ranked)
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["rank", "case_number", "score", "band", "decision_date", "published_date", "chamber", "language",
                        "title", "explanation_de"])
            for k, r in enumerate(rs, 1):
                w.writerow([k, r["case_number"], f"{r['score']:.2f}", r["band"], r["decision_date"], r["published_date"] or "",
                            r["chamber"], r["language"], r["title"] or "", r["explanation_de"]])
    print(f"[relevance] wrote results/: triage.jsonl, relevance.jsonl, {MODEL_PATH.name}, "
          + ", ".join(p.name for p in CSV_PATHS.values()), flush=True)


def evaluate(rows: dict, fits: dict) -> dict:
    """Held-out quality on the labelled quarters (each scored by the model fitted on the other quarter)."""
    import numpy as np
    out = {"generated": store.now(), "model": MODEL_VERSION, "fits": {k: f.describe() for k, f in fits.items()}, "held_out": {}}
    for q in QUARTERS:
        g = [r for r in rows.values() if r["quarter"] == q]
        y = np.array([r["y"] for r in g], bool)
        uv = np.array([r["g"]["area"] == "UV/MV" for r in g])
        s = np.array([r["score"] for r in g], float)
        m = S.f2([r["in_list"] for r in g], y)
        out["held_out"][q] = {"n": len(g), "positives": int(y.sum()), "auc": S.auc(s, y), "auc_uv": S.auc(s[uv], y[uv]),
                              "auc_iv": S.auc(s[~uv], y[~uv]), "top30": int(y[np.argsort(-s, kind="stable")[:30]].sum()),
                              "list_f2": round(m["f2"], 4), "list_recall": round(m["recall"], 4), "list_flagged": m["flagged"]}
    q2 = [r for r in rows.values() if r["quarter"] == "2026 Q2"]
    out["q2"] = {"n": len(q2), "in_list": sum(1 for r in q2 if r["in_list"]),
                 "verdicts": {v: sum(1 for r in q2 if (r.get("judge") or {}).get("verdict") == v) for v in S.VERDICTS}}
    EVAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    EVAL_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


# ====================================================================== UI: how the score was computed
def breakdown(c, decision_id: str) -> dict:
    """Recompute one ruling's score from the stored model, factor by factor, and check it against the stored row."""
    row = store.row(c, "SELECT score, band, model FROM triage WHERE id=?", (decision_id,))
    if not row:
        return {"available": False, "reason": "not_scored"}
    if " outside the gate" in (row["model"] or ""):
        return {"available": False, "reason": "outside"}
    loaded = load_models()
    if loaded is None:
        return {"available": False, "reason": "no_model"}
    models, doc = loaded
    if not (row["model"] or "").endswith(doc["signature"]):
        return {"available": False, "reason": "stale"}
    d = store.row(c, "SELECT * FROM decisions WHERE id=?", (decision_id,))
    rel = store.row(c, "SELECT * FROM relevance WHERE id=?", (decision_id,))
    g = gate.check(d) if d else None
    if not (g and rel):
        return {"available": False, "reason": "not_scored"}
    key = model_key(gate.quarter(d["decision_date"]))
    m = models[key]
    x = S.features(g["area"], g["outcome"], json.loads(rel["card"] or "null"), json.loads(rel["judge"] or "null"))
    contrib = m.contributions(x)
    logit = m.logit(x)
    est = round(100.0 * _sigmoid(logit), 2)
    ov = overrides(c).get(decision_id)
    factors = [{"key": n, "value": x[n], "typical": round(float(m.mean[i]), 4), "weight": round(contrib[n], 3),
                "coef": round(float(m.coef[i]), 3)} for i, n in enumerate(m.names)]
    factors.sort(key=lambda f: -abs(f["weight"]))
    return {"available": True, "decided_by": "relevance",
            "model": {"key": key, "quarters": m.meta.get("quarters"), "n": m.meta.get("n"), "n_pos": m.meta.get("n_pos"),
                      "overrides": m.meta.get("n_override"), "created": doc.get("created"), "signature": doc["signature"],
                      "version": doc.get("version")},
            "intercept": round(m.intercept, 3), "cut": round(100 * m.cut, 2), "start_score": round(100.0 * _sigmoid(m.intercept), 2),
            "logit": round(logit, 3), "estimate": est, "model_score": est, "score": row["score"], "band": row["band"],
            "in_list": bool(rel["in_list"]), "rule_flag": S.rule_flag(x),
            "override": None if not ov else {"relevant": bool(ov["relevant"]), "score": ov.get("score")},
            "matches": bool(ov) or abs(est - row["score"]) < 0.01, "factors": factors,
            "card": {k: rel[k] for k in ("court_action", "standard_of_review", "legal_question", "rule_stated")},
            "judge": {"verdict": rel["verdict"], "reason": rel["judge_reason"], "closest_pick": rel["closest_pick"]}}


def track_record(c) -> dict:
    """How often Suva picked rulings that got a similar held-out score (labelled quarters, oof models only)."""
    rows = store.rows(c, """SELECT t.score, t.model, EXISTS(SELECT 1 FROM labels l WHERE l.decision_id = t.id) AS pos
        FROM triage t JOIN decisions d ON d.id = t.id WHERE d.decision_date BETWEEN '2025-10-01' AND '2026-03-31'
          AND t.id NOT IN (SELECT id FROM overrides WHERE relevant IS NOT NULL)""")
    rows = [r for r in rows if " oof_q4" in (r["model"] or "") or " oof_q1" in (r["model"] or "")]
    bins = [{"lo": lo, "hi": min(hi, 100.0), "n": sum(1 for r in rows if lo <= r["score"] < hi),
             "listed": sum(r["pos"] for r in rows if lo <= r["score"] < hi)} for lo, hi in zip(TRACK_BINS, TRACK_BINS[1:])]
    high = [r for r in rows if r["score"] >= BAND_HIGH]
    return {"quarters": list(QUARTERS), "n": len(rows), "listed": sum(r["pos"] for r in rows), "bins": bins,
            "high": {"n": len(high), "listed": sum(r["pos"] for r in high)},
            "below_medium_listed": sum(r["pos"] for r in rows if r["score"] < 10)}


def score_decision(c, decision_id: str, force: bool = False) -> dict:
    """Score one ruling already in `decisions` (e.g. added by hand in the UI); writes and returns its triage row."""
    d = store.row(c, "SELECT * FROM decisions WHERE id=?", (decision_id,))
    if not d:
        raise KeyError(f"decision {decision_id!r} not in decisions table")
    loaded = load_models()
    if loaded is None:
        raise RuntimeError("no relevance model yet: run `suva relevance` once")
    models, doc = loaded
    sig = doc["signature"]
    ov = overrides(c).get(decision_id)
    g = gate.check(d)
    if not g:
        write_triage(c, outside_row(d, sig, ov))
    else:
        q = gate.quarter(d["decision_date"])
        r = {"d": d, "g": g, "quarter": q, "policy": anchor_policy(q), "case_number": d["case_number"]}
        load_artifacts(c, {decision_id: r}, None, force)
        if not r.get("card"):
            r["card"] = K.card(d)
        if "evidence" not in r and M.available():
            cut = ANCHORS_BEFORE.get(q)
            anchors = [a for a in picks(c) if cut is None or (a["decision_date"] or "") < cut]
            docs = {a["case_number"]: a for a in anchors}
            docs[d["case_number"]] = d
            r["evidence"] = M.evidence([p for x in docs.values() for p in M.passage_rows(x)], [[d["case_number"]]],
                                       sorted({a["case_number"] for a in anchors})).get(d["case_number"]) or []
        if "judge" not in r and r.get("evidence"):
            r["judge"] = J.judge(d, r["evidence"], summaries(c))
        ev = r.get("evidence") or []
        r["pick_id"] = pick_ids(c).get(ev[0]["anchor"]) if ev else None
        rel, tri = score_row(r, models, sig, ov)
        store.upsert_relevance(c, rel, commit=False)
        write_triage(c, tri)
    c.commit()
    out = store.row(c, "SELECT * FROM triage WHERE id=?", (decision_id,))
    out["signals"] = json.loads(out["signals"] or "[]")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="suva relevance", description="Relevance scoring: rules + legal-point card + grounded judge.")
    ap.add_argument("--no-llm", action="store_true", help="no Apertus calls: reuse stored or cached cards and judge answers")
    ap.add_argument("--seed-from", type=Path, help="reuse cards / evidence / judge from a relevance-pack output folder "
                                                   "(e.g. analysis/relevance_pack/output)")
    ap.add_argument("--force", action="store_true", help="ignore the artifacts stored in the relevance table")
    ap.add_argument("--id", action="append", help="score single decision id(s)")
    ap.add_argument("--no-export", action="store_true", help="do not rewrite results/")
    a = ap.parse_args(argv)
    c = store.connect()
    if a.id:
        for i in a.id:
            r = score_decision(c, i, a.force)
            print(f"{i}: {r['score']:.1f} {r['band']}  {r['model']}")
        return 0
    ev = run(c, use_llm=not a.no_llm, seed=a.seed_from, force=a.force, write_results=not a.no_export)
    for q, v in (ev.get("held_out") or {}).items():
        print(f"  {q} held out ({v['positives']} picks): AUC {v['auc']:.3f}  AUC-UV {v['auc_uv']:.3f}  top30 {v['top30']}  "
              f"list F2 {v['list_f2']:.3f} (recall {v['list_recall']:.2f}, {v['list_flagged']} flagged)")
    if ev.get("q2"):
        print(f"  Q2: {ev['q2']['in_list']} of {ev['q2']['n']} gated rulings on the list")
    return 0
