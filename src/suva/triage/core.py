"""Relevance triage: evidence -> logistic score -> explanation (+ Apertus reading of the candidates).

Pipeline per decision
  1. features.extract      deterministic evidence (legal area, parties, Suva, outcome, panel, BGE flag, length ...)
  2. model.Model           small L2 logistic regression over features.MODEL_FEATURES, fitted on Suva's complete
                           2025 Q4 / 2026 Q1 lists (+ the Q3 2025 example summaries as extra positives
                           + expert overrides)
  3. assess.assess         Apertus 70B reading of the ~6 % candidates (accident / invalidity / private insurance
                           judgements on the merits, or anything with a concrete UVG link): states the legal question
                           in DE and FR for the explanation.  It does NOT enter the score: none of the LLM readings we
                           tried (two rubrics, 70B and 70B-thinking, listwise in-context rating) ranked better than the
                           structural model on the held-out quarter (results/triage_eval.json).
  4. explain               DE/FR explanation + evidence chips; triage row via store.upsert_triage

Score scale: score = 100 * sigmoid(logit - t), where t is the F2-optimal cut on the out-of-fold scores of the
labelled quarters.  50 is therefore the validated "relevant" cut; band high >= 50, medium >= 20, low < 20.

Leakage rules
  * a train-pool decision decided in 2025 Q4 is scored by a model fitted on the 2026 Q1 labels only (and vice
    versa); Q3 2025 decisions by a model that never saw the Q3 example summaries;
  * Q2 2026 decisions use the production model fitted on both labelled quarters;
  * the LLM prompt contains no Q4/Q1 material (see assess.py), and the LLM does not change any score.
Expert overrides (overrides table) are added as labelled rows (weight OVERRIDE_WEIGHT) to every fit and pin the
overridden decision's own score (relevant -> >= 90, not relevant -> <= 5, or the expert's own score).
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
from . import assess, explain, features as F
from .model import C_DEFAULT, Model

QUARTERS = {"2025 Q4": ("2025-10-01", "2025-12-31"), "2026 Q1": ("2026-01-01", "2026-03-31")}
Q3 = ("2025-07-01", "2025-09-30")
Q2_POOLS = ("q2-2026-decided", "q2-2026")
MODEL_PATH = config.VAR_DIR / "triage_model.json"
EVAL_PATH = config.RESULTS_DIR / "triage_eval.json"
CSV_PATH = config.RESULTS_DIR / "predictions_q2_2026.csv"
CSV_PUBLISHED_PATH = config.RESULTS_DIR / "predictions_q2_2026_published.csv"
OVERRIDE_WEIGHT = 3.0
USE_Q3_EXAMPLES = True        # the Q3 2025 example summaries are extra positives (no Q3 negatives are known)
BAND_MEDIUM = 20.0
BAND_HIGH = 50.0
SLIM = ("id", "case_number", "decision_date", "published_date", "chamber", "subject_area", "title", "starred",
        "language", "chars")
MODEL_VERSION = "triage-v3"


# ====================================================================== preparation
def prepare(d: dict) -> dict:
    """Deterministic part for one full decisions row (drops the text afterwards)."""
    f = F.extract(d)
    return {"d": {k: d.get(k) for k in SLIM}, "f": f, "vec": F.vector(f), "x": F.model_vector(f),
            "arts": explain.top_articles(d.get("full_text") or ""), "cand": F.is_candidate(f)}


def _fetch(c, ids: list[str], cols: str = "*") -> list[dict]:
    out = []
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        out += store.rows(c, f"SELECT {cols} FROM decisions WHERE id IN ({','.join('?' * len(chunk))})", chunk)
    return out


def load_prepared(c, ids: list[str]) -> dict[str, dict]:
    return {r["id"]: prepare(r) for r in _fetch(c, ids)}


def run_llm(c, prep: dict[str, dict], progress: str | None = "llm") -> None:
    """Attach the Apertus reading to every candidate (cached; failures are kept as None).

    Rows are read in the main thread: the sqlite connection must not be shared by the worker threads."""
    todo = [i for i, p in prep.items() if p["cand"] and "llm" not in p]
    if not todo:
        return
    t = time.time()
    for k in range(0, len(todo), 200):
        chunk = todo[k:k + 200]
        rows = {r["id"]: r for r in _fetch(c, chunk)}
        res = llm.pmap(assess.assess, [rows[i] for i in chunk], progress=progress)
        for i, a in zip(chunk, res):
            prep[i]["llm"] = None if isinstance(a, Exception) else a
            if isinstance(a, Exception):
                print(f"  LLM failed for {prep[i]['d']['case_number']}: {str(a)[:160]}", file=sys.stderr)
    if progress:
        print(f"[llm] {len(todo)} readings in {time.time() - t:.0f}s  usage={llm.usage}", flush=True)


# ====================================================================== labels / training data
def labels(c) -> dict[str, str]:
    """decision_id -> quarter, for Suva's complete Q4 2025 / Q1 2026 lists."""
    return {r["decision_id"]: r["quarter"] for r in store.rows(c, "SELECT decision_id, quarter FROM labels "
                                                                  "WHERE decision_id IS NOT NULL")}


def q3_examples(c) -> set[str]:
    return {r["id"] for r in store.rows(c, "SELECT d.id FROM examples e JOIN decisions d ON d.id=e.decision_id "
                                           "WHERE d.decision_date BETWEEN ? AND ?", Q3)}


def overrides(c) -> dict[str, dict]:
    return {r["id"]: r for r in store.rows(c, "SELECT * FROM overrides WHERE relevant IS NOT NULL")}


def in_window(p: dict, w: tuple[str, str]) -> bool:
    dd = p["d"]["decision_date"] or ""
    return w[0] <= dd <= w[1]


def training_set(prep, lab, quarters, q3ex: set[str], ovr: dict):
    """Rows for one fit: every train decision decided in `quarters` (label = on Suva's list),
    plus Q3 example summaries as positives, plus expert overrides (weighted)."""
    X, y, w = [], [], []
    for i, p in prep.items():
        if i in ovr:
            continue
        if p.get("train") and any(in_window(p, QUARTERS[q]) for q in quarters):
            X.append(p), y.append(int(i in lab)), w.append(1.0)
        elif i in q3ex:
            X.append(p), y.append(1), w.append(1.0)
    for i, o in ovr.items():
        if i in prep:
            X.append(prep[i]), y.append(int(bool(o["relevant"]))), w.append(OVERRIDE_WEIGHT)
    return X, y, w


def group_rates(X: list[dict], y: list[int]) -> dict:
    """How often Suva wrote up decisions of each group in this training set (quoted in the explanations)."""
    out: dict[str, dict] = {}
    for p, t in zip(X, y):
        g = explain.group_of(p["f"])
        r = out.setdefault(g, {"n": 0, "pos": 0})
        r["n"] += 1
        r["pos"] += t
    return out


def fit(prep, lab, quarters, q3ex, ovr, C=C_DEFAULT, tag="") -> Model:
    X, y, w = training_set(prep, lab, quarters, q3ex, ovr)
    # the base rates quoted to the lawyer come from the labelled quarters only (not the positives-only Q3 rows)
    lq = [(p, t) for p, t in zip(X, y) if p.get("train") and any(in_window(p, QUARTERS[q]) for q in quarters)]
    meta = {"tag": tag, "quarters": list(quarters), "q3_examples": len(q3ex), "overrides": len(ovr),
            "rates": group_rates([p for p, _ in lq], [t for _, t in lq])}
    return Model.fit([p["x"] for p in X], y, w, names=list(F.MODEL_FEATURES), C=C, meta=meta)


# ====================================================================== models bundle
def fit_bundle(prep, lab, q3ex, ovr, C=C_DEFAULT) -> dict[str, Model]:
    q3 = q3ex if USE_Q3_EXAMPLES else set()
    return {
        "prod": fit(prep, lab, list(QUARTERS), q3, ovr, C, tag="Q2 2026 and new decisions: fitted on Q4 2025 + Q1 2026"),
        "oof_q4": fit(prep, lab, ["2026 Q1"], q3, ovr, C, tag="2025 Q4 decisions: fitted on Q1 2026 only"),
        "oof_q1": fit(prep, lab, ["2025 Q4"], q3, ovr, C, tag="2026 Q1 decisions: fitted on Q4 2025 only"),
        "oof_q3": fit(prep, lab, list(QUARTERS), set(), ovr, C, tag="Q3 2025 decisions: without the Q3 examples"),
    }


def model_key(p: dict) -> str:
    """Which fitted model may score this decision without having seen its label."""
    if not p.get("train"):
        return "prod"
    for key, q in (("oof_q4", "2025 Q4"), ("oof_q1", "2026 Q1")):
        if in_window(p, QUARTERS[q]):
            return key
    if in_window(p, Q3):
        return "oof_q3"
    return "prod"


def save_bundle(b: dict, cal: dict, signature: str) -> None:
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    MODEL_PATH.write_text(json.dumps({
        "signature": signature, "version": MODEL_VERSION, "prompt_version": assess.PROMPT_VERSION,
        "calibration": cal, "created": store.now(), "models": {k: m.to_json() for k, m in b.items()}},
        ensure_ascii=False, indent=1), encoding="utf-8")


def load_bundle() -> tuple[dict, dict, str] | None:
    if not MODEL_PATH.exists():
        return None
    j = json.loads(MODEL_PATH.read_text(encoding="utf-8"))
    if j.get("version") != MODEL_VERSION:
        return None
    return {k: Model.from_json(v) for k, v in j["models"].items()}, j["calibration"], j["signature"]


# ====================================================================== scoring one decision
def to_score(logit: float, cal: dict) -> float:
    z = logit - cal["t"]
    return 100.0 / (1.0 + math.exp(-z)) if z > -50 else 0.0


def score_prepared(p: dict, b: dict, cal: dict, ovr: dict | None) -> dict:
    key = model_key(p)
    m = b[key]
    logit = m.logit(p["x"])
    score = round(to_score(logit, cal), 2)
    used = f"{MODEL_VERSION} {key}"
    if ovr:  # expert verdict pins the decision's own score
        if ovr.get("score") is not None:
            score = float(ovr["score"])
        else:
            score = max(score, 90.0) if ovr["relevant"] else min(score, 5.0)
        used += " + expert override"
    band = explain.band_of(score, {"high": BAND_HIGH, "medium": BAND_MEDIUM})
    a = p.get("llm")
    chip_list = explain.chips(p["f"], p["vec"], m.contributions(p["x"]), a, p["arts"], ovr)
    de, fr = explain.explanations(p["d"], p["f"], a, chip_list, score, band, ovr, m.meta.get("rates"))
    return {"id": p["d"]["id"], "score": score, "band": band, "logit": logit,
            "rule_score": round(100.0 * m.proba(p["x"]), 2),  # raw model probability (before the score mapping)
            "llm_score": (a["relevanz"] * 10.0 if a else None), "explanation_de": de, "explanation_fr": fr,
            "signals": chip_list, "model": used + (f" + {assess.MODEL} reading" if a else "")}


def write_row(c, r: dict, signature: str, commit: bool = False) -> None:
    store.upsert_triage(c, r["id"], score=r["score"], band=r["band"], rule_score=r["rule_score"],
                        llm_score=r["llm_score"], explanation_de=r["explanation_de"],
                        explanation_fr=r["explanation_fr"], signals=r["signals"],
                        model=f"{r['model']} | {signature}", commit=commit)


def rank_key(r: dict, p: dict) -> tuple:
    """Deterministic order: score, then the unrounded logit, then the newer decision, then the case number."""
    return (-r["score"], -r.get("logit", 0.0), tuple(-ord(ch) for ch in (p["d"]["decision_date"] or "")),
            p["d"]["case_number"] or "")


# ====================================================================== metrics
def f2(pr: float, rc: float) -> float:
    return round(5 * pr * rc / (4 * pr + rc), 3) if pr + rc else 0.0


def metrics(ranked_y: list[int], scores: list[float] | None = None, threshold: float | None = None) -> dict:
    """ranked_y: labels in ranked order (best first)."""
    P = sum(ranked_y)
    out = {"n": len(ranked_y), "positives": P}
    for k in (10, 30, 50, 100):
        out[f"recall@{k}"] = round(sum(ranked_y[:k]) / P, 3) if P else None
    for k in (10, 30):
        out[f"precision@{k}"] = round(sum(ranked_y[:k]) / k, 3)
    out["f2@30"] = f2(sum(ranked_y[:30]) / 30, sum(ranked_y[:30]) / P if P else 0)
    if scores is not None and threshold is not None:
        sel = [y for y, s in zip(ranked_y, scores) if s >= threshold]
        tp = sum(sel)
        pr, rc = (tp / len(sel) if sel else 0.0), (tp / P if P else 0.0)
        out.update({"threshold": round(threshold, 3), "selected": len(sel), "precision@thr": round(pr, 3),
                    "recall@thr": round(rc, 3), "f2@thr": f2(pr, rc)})
    return out


def best_f2_threshold(pairs: list[tuple[float, int]]) -> float:
    """F2-optimal cut on (score, label) pairs: the score of the last selected item."""
    P = sum(y for _, y in pairs)
    best, best_t, tp = -1.0, 0.0, 0
    for k, (s, y) in enumerate(sorted(pairs, key=lambda t: -t[0]), 1):
        tp += y
        v = f2(tp / k, tp / P)
        if v > best:
            best, best_t = v, s
    return best_t


def pooled(v: dict) -> dict:
    qs = [q for q in v if q in QUARTERS]
    P = sum(v[q]["positives"] for q in qs)
    out = {f"recall@{k}": round(sum(v[q][f"recall@{k}"] * v[q]["positives"] for q in qs) / P, 3)
           for k in (10, 30, 50, 100)}
    for k in ("precision@10", "precision@30", "f2@30", "f2@thr"):
        if all(isinstance(v[q].get(k), (int, float)) for q in qs):
            out[k] = round(sum(v[q][k] for q in qs) / len(qs), 3)
    return out


# ====================================================================== evaluation
FOLDS = [("2025 Q4", "2026 Q1"), ("2026 Q1", "2025 Q4")]

# Measured with exploratory scripts on the same protocol (not re-run by `suva triage --eval`, which only
# recomputes what the shipped pipeline can reproduce from its own cache).  AUC = ranking quality *inside*
# a block of decisions (UV / IV judgements on the merits), test quarters 2025 Q4 / 2026 Q1.
TRIED_OFFLINE = [
    {"idea": "Rubric v3 (Suva lawyer's write-up criteria + 10 Q3 key statements), 70B, full text, probability 0-100",
     "auc_within_uv_merits": [0.65, 0.53], "auc_within_iv_merits": [0.54, 0.65], "verdict": "no gain over v2 / length"},
    {"idea": "Same rubric, apertus-v1-5-70b-thinking with real reasoning (~720 tokens per call)",
     "auc_within_uv_merits": [0.48, 0.54], "verdict": "worse; thinking only engages when the instruction is in the "
                                                      "user turn, answer follows <|inner_suffix|>"},
    {"idea": "Listwise in-context rating: the other quarter's decisions with Suva's actual choice as context, 70B rates "
             "batches of 10 (2 shuffles)", "auc_within_uv_merits": [0.35, 0.57], "auc_within_iv_merits": [0.41, 0.68],
     "verdict": "unstable between shuffles (0.51 vs 0.30 on the same set): noise"},
    {"idea": "TF-IDF similarity of the judgement to Suva's human summaries from other quarters (mean / max)",
     "auc_within_uv_merits": [0.73, 0.52], "auc_within_iv_merits": [0.55, 0.35], "verdict": "inconsistent sign: noise"},
    {"idea": "Judgement length alone (for comparison)", "auc_within_uv_merits": [0.65, 0.73],
     "auc_within_iv_merits": [0.56, 0.45], "verdict": "kept (log_chars feature)"},
]


def evaluate(prep, lab, q3ex, verbose=True) -> dict:
    """Fit on one labelled quarter, rank every train-pool decision decided in the other; both directions."""
    def universe(q):
        return [p for p in prep.values() if p.get("train") and in_window(p, QUARTERS[q])]

    def y_of(ps):
        return [int(p["d"]["id"] in lab) for p in ps]

    variants: dict[str, dict] = {}
    # ---------------- deterministic baselines (no fitting)
    base = {
        "baseline: keyword 'Suva' in the text (most mentions first)": (
            lambda p: p["f"]["suva_mentioned"], lambda p: (-p["f"]["suva_mentions"], p["d"]["case_number"])),
        "baseline: subject area accident insurance (most UVG citations first)": (
            lambda p: p["f"]["area"] in ("uv", "mv"), lambda p: (-p["f"]["uvg_n"], p["d"]["case_number"])),
    }
    for name, (sel, order) in base.items():
        v = {}
        for _, test in FOLDS:
            U = universe(test)
            inset = sorted([p for p in U if sel(p)], key=order)
            rest = sorted([p for p in U if not sel(p)], key=lambda p: p["d"]["case_number"])
            m = metrics(y_of(inset) + y_of(rest))
            tp, P = sum(y_of(inset)), sum(y_of(U))
            pr, rc = (tp / len(inset) if inset else 0), tp / P
            m.update({"threshold": "set membership", "selected": len(inset), "precision@thr": round(pr, 3),
                      "recall@thr": round(rc, 3), "f2@thr": f2(pr, rc)})
            v[test] = m
        variants[name] = v

    # ---------------- fitted variants (same fitting code as production)
    def llm_x(p):
        a = p.get("llm")
        return {**p["x"], "llm_relevanz": a["relevanz"] / 10 if a else 0.0, "llm_grundsatz": a["grundsatz"] / 3 if a
                else 0.0, "llm_uv": a["uv_bezug"] / 3 if a else 0.0}

    fitted = {
        "previous configuration: 21-feature evidence vector, C=0.3": (lambda p: p["vec"], 0.3),
        "previous + Apertus 70B reading (relevance, principle, UV link) as features": (
            lambda p: {**p["vec"], **{k: v for k, v in llm_x(p).items() if k.startswith("llm_")}}, 0.3),
        "SHIPPED: 12 structural features, C=0.1": (lambda p: p["x"], C_DEFAULT),
        "shipped + Apertus 70B reading as features": (llm_x, C_DEFAULT),
    }
    for name, (vec, C) in fitted.items():
        v = {}
        for train_q, test in FOLDS:
            X, y, _ = training_set(prep, lab, [train_q], q3ex if USE_Q3_EXAMPLES else set(), {})
            names = sorted(vec(X[0]))
            m = Model.fit([vec(p) for p in X], y, names=names, C=C)
            thr = best_f2_threshold([(m.logit(vec(p)), int(p["d"]["id"] in lab)) for p in universe(train_q)])
            U = universe(test)
            sc = {p["d"]["id"]: m.logit(vec(p)) for p in U}
            U.sort(key=lambda p: (-sc[p["d"]["id"]], p["d"]["case_number"]))
            v[test] = metrics(y_of(U), [sc[p["d"]["id"]] for p in U], thr)
        variants[name] = v
    for v in variants.values():
        v["pooled"] = pooled(v)
    if verbose:
        print(f"{'variant':76s} {'test':8s} {'R@10':>5s} {'R@30':>5s} {'R@50':>5s} {'R@100':>5s} {'P@30':>5s} "
              f"{'F2thr':>6s}")
        for name, v in variants.items():
            for q, m in v.items():
                print(f"{name[:76]:76s} {q:8s} {m.get('recall@10', 0):5.2f} {m.get('recall@30', 0):5.2f} "
                      f"{m.get('recall@50', 0):5.2f} {m.get('recall@100', 0):5.2f} {m.get('precision@30', 0):5.2f} "
                      f"{m.get('f2@thr') or 0:6.2f}")
    return {"protocol": "Fit on one labelled quarter (every train decision decided in it; label = on Suva's complete "
                        "list) plus the 23 Q3 2025 example summaries as extra positives; rank all ~2,000 train-pool "
                        "decisions decided in the other quarter; both directions. F2@thr uses the F2-optimal cut of "
                        "the training quarter. 'pooled' = recall weighted by positives, precision/F2 averaged.",
            "variants": variants, "tried_offline_not_shipped": TRIED_OFFLINE}


def q3_check(prep, q3ex, b, cal) -> dict:
    """Sanity check on Q3 2025 (incomplete list -> recall of the example summaries only)."""
    U = [p for p in prep.values() if p.get("train") and in_window(p, Q3)]
    m = b["oof_q3"]
    sc = {p["d"]["id"]: m.logit(p["x"]) for p in U}
    U.sort(key=lambda p: (-sc[p["d"]["id"]], p["d"]["case_number"]))
    ry = [int(p["d"]["id"] in q3ex) for p in U]
    return {"note": "Q3 2025: only Suva's 23 example summaries are known positives (list incomplete), so only their "
                    "recall is meaningful; model fitted on Q4+Q1 without the Q3 examples.",
            "n": len(U), "known_positives": sum(ry),
            **{f"recall@{k}": round(sum(ry[:k]) / max(1, sum(ry)), 3) for k in (30, 50, 100)}}


def pool_evidence(c) -> dict:
    r = store.rows(c, "SELECT l.quarter, l.case_number, d.decision_date, d.published_date FROM labels l "
                      "JOIN decisions d ON d.id=l.decision_id")

    def q(date):
        return f"{date[:4]} Q{(int(date[5:7]) - 1) // 3 + 1}"

    n_pub_q1 = store.row(c, "SELECT count(*) n FROM decision_pools p JOIN decisions d ON d.id=p.id "
                            "WHERE p.pool='q2-2026' AND d.decision_date < '2026-04-01'")["n"]
    return {
        "question": "Does a label's quarter refer to the decision date or the publication date?",
        "matched_labels": len(r),
        "label_quarter_equals_decision_date_quarter": sum(q(x["decision_date"]) == x["quarter"] for x in r),
        "label_quarter_equals_published_date_quarter": sum(bool(x["published_date"]) and
                                                           q(x["published_date"]) == x["quarter"] for x in r),
        "published_in_following_quarter": sorted(x["case_number"] for x in r if x["published_date"]
                                                 and q(x["published_date"]) != x["quarter"]),
        "conclusion": f"Labels are grouped by decision date: all {len(r)} matched labels were decided inside their "
                      f"quarter, while the publication date falls in the following quarter for many of them. We "
                      f"therefore rank the q2-2026-decided pool (decided 1 Apr - 30 Jun 2026) -> "
                      f"predictions_q2_2026.csv. The {n_pub_q1} q2-2026 decisions published in Q2 but decided in Q1 "
                      f"belong to the Q1 list by this convention; the publication-date pool is ranked separately "
                      f"(predictions_q2_2026_published.csv) with the same model.",
    }


# ====================================================================== orchestration
def _code_hash() -> str:
    """Rows are re-written when the feature / explanation code changes, not only when the model does."""
    h = hashlib.sha1()
    for mod in (F, explain, assess):
        h.update(Path(mod.__file__).read_bytes())
    return h.hexdigest()[:10]


def signature_of(b: dict, cal: dict) -> str:
    blob = json.dumps({k: m.to_json() for k, m in b.items()} | {"cal": cal, "v": MODEL_VERSION, "code": _code_hash(),
                                                                 "p": assess.PROMPT_VERSION}, sort_keys=True)
    return "triage-" + hashlib.sha1(blob.encode()).hexdigest()[:10]


def build(c, pools: list[str], limit: int | None, verbose=True, use_llm=True, with_q3=False):
    """Prepare all decisions needed (training window + Q3 examples + overrides + pools to score); run the LLM."""
    t = time.time()
    train_ids = {r["id"] for r in store.rows(c, "SELECT id FROM decision_pools WHERE pool='train'")}
    lab, q3ex, ovr = labels(c), q3_examples(c), overrides(c)
    need = {r["id"] for r in store.rows(c, "SELECT id FROM decisions WHERE decision_date BETWEEN ? AND ?",
                                        (QUARTERS["2025 Q4"][0], QUARTERS["2026 Q1"][1]))} & train_ids
    need |= q3ex | set(ovr)
    if with_q3:  # whole Q3 2025 window for the sanity check
        need |= {r["id"] for r in store.rows(c, "SELECT id FROM decisions WHERE decision_date BETWEEN ? AND ?", Q3)
                 } & train_ids
    score_ids: list[str] = []
    for pool in pools:
        ids = [r["id"] for r in store.rows(c, "SELECT p.id FROM decision_pools p JOIN decisions d ON d.id=p.id "
                                              "WHERE p.pool=? ORDER BY d.decision_date DESC, d.id", (pool,))]
        score_ids += ids[:limit] if limit else ids
    score_ids += sorted(ovr)  # an expert verdict always refreshes that decision's own row
    score_ids = list(dict.fromkeys(score_ids))
    need |= set(score_ids)
    prep = load_prepared(c, sorted(need))
    for i, p in prep.items():
        p["train"] = i in train_ids
    if verbose:
        print(f"[triage] prepared {len(prep)} decisions in {time.time() - t:.0f}s "
              f"({sum(p['cand'] for p in prep.values())} candidates for the Apertus reading)", flush=True)
    if use_llm:  # only the decisions we score (+ the labelled window when evaluating the LLM variants)
        need_llm = {i: prep[i] for i in score_ids} | ({i: p for i, p in prep.items() if p["train"]} if with_q3 else {})
        run_llm(c, need_llm)
    return prep, lab, q3ex, ovr, score_ids


def write_csv(prep, rows_by_id, ids: list[str], path: Path) -> None:
    ids = [i for i in ids if i in rows_by_id]
    ids.sort(key=lambda i: rank_key(rows_by_id[i], prep[i]))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["rank", "case_number", "score", "band", "decision_date", "published_date", "chamber", "language",
                    "title", "explanation_de"])
        for k, i in enumerate(ids, 1):
            d, r = prep[i]["d"], rows_by_id[i]
            w.writerow([k, d["case_number"], f"{r['score']:.2f}", r["band"], d["decision_date"],
                        d["published_date"] or "", d["chamber"], d["language"], d["title"] or "", r["explanation_de"]])
    print(f"[triage] wrote {path} ({len(ids)} rows)", flush=True)


def calibrate(prep, lab, b) -> dict:
    """t = F2-optimal logit cut on the out-of-fold scores of the two labelled quarters (score 50 there)."""
    oof = [(b[model_key(p)].logit(p["x"]), int(p["d"]["id"] in lab)) for p in prep.values()
           if p.get("train") and any(in_window(p, w) for w in QUARTERS.values())]
    return {"t": round(best_f2_threshold(oof), 4), "basis": "F2-optimal cut on out-of-fold logits, 2025 Q4 + 2026 Q1"}


def run(c, pools: list[str], limit: int | None = None, force: bool = False, do_eval: bool = False,
        use_llm: bool = True) -> dict:
    t0 = time.time()
    prep, lab, q3ex, ovr, score_ids = build(c, pools, limit, use_llm=use_llm, with_q3=do_eval)
    out: dict = {}
    b = fit_bundle(prep, lab, q3ex, ovr)
    cal = calibrate(prep, lab, b)
    sig = signature_of(b, cal)
    save_bundle(b, cal, sig)
    print(f"[triage] model {sig}: score 50 at logit {cal['t']}; production coefficients (standardised):", flush=True)
    for n, w in b["prod"].describe():
        print(f"    {n:18s} {w:+.3f}")
    existing = {r["id"]: r["model"] for r in store.rows(c, "SELECT id, model FROM triage")}
    rows_by_id, written = {}, 0
    for k, i in enumerate(score_ids, 1):
        r = score_prepared(prep[i], b, cal, ovr.get(i))
        rows_by_id[i] = r
        if force or not (existing.get(i) or "").endswith(sig):
            write_row(c, r, sig)
            written += 1
        if k % 1000 == 0:
            c.commit()
    c.commit()
    print(f"[triage] scored {len(score_ids)} decisions, wrote {written} triage rows", flush=True)
    for pool, path in (("q2-2026-decided", CSV_PATH), ("q2-2026", CSV_PUBLISHED_PATH)):
        if pool in pools and not limit and use_llm:  # --no-llm must not overwrite the committed list
            ids = [r["id"] for r in store.rows(c, "SELECT id FROM decision_pools WHERE pool=?", (pool,))]
            write_csv(prep, rows_by_id, ids, path)
    if do_eval:
        res = evaluate(prep, lab, q3ex)
        final = {}
        for q in QUARTERS:
            U = [p for p in prep.values() if p.get("train") and in_window(p, QUARTERS[q])]
            rs = {p["d"]["id"]: score_prepared(p, b, cal, None) for p in U}
            U.sort(key=lambda p: rank_key(rs[p["d"]["id"]], p))
            final[q] = metrics([int(p["d"]["id"] in lab) for p in U], [rs[p["d"]["id"]]["score"] for p in U], 50.0)
        final["pooled"] = pooled(final)
        q2ids = {r["id"] for r in store.rows(c, "SELECT id FROM decision_pools WHERE pool='q2-2026-decided'")}
        q2 = sorted((r["score"] for i, r in rows_by_id.items() if i in q2ids), reverse=True)
        out = {
            "generated": store.now(),
            "pool_question": pool_evidence(c),
            "shipped_configuration": {
                "description": "L2 logistic regression (C=0.1) over 12 structural features "
                               f"({', '.join(F.MODEL_FEATURES)}); Q3 2025 example summaries as extra positives; "
                               "Apertus 70B reading of candidates used for the explanation only. Score = 100*sigmoid("
                               "logit - t), t = F2-optimal cut on the out-of-fold scores, so score 50 = that cut; "
                               "bands high >= 50, medium >= 20.",
                "held_out": {**final, "note": "each labelled quarter scored by the model fitted on the other quarter "
                                              "(exactly the triage rows written for the train pool); F2@thr at score "
                                              "50, a cut chosen on these same out-of-fold scores (slightly optimistic)"},
                "q2_2026_decided": {"n": len(q2), "score_at_rank_10": round(q2[9], 1) if len(q2) >= 10 else None,
                                    "score_at_rank_30": round(q2[29], 1) if len(q2) >= 30 else None,
                                    "n_high": sum(s >= BAND_HIGH for s in q2),
                                    "n_medium": sum(BAND_MEDIUM <= s < BAND_HIGH for s in q2)},
                "coefficients_standardised": dict(b["prod"].describe()),
            },
            "cross_quarter_comparison": res,
            "q3_sanity_check": q3_check(prep, q3ex, b, cal),
            "llm_usage_this_run": dict(llm.usage),
            "runtime_s": round(time.time() - t0),
        }
        EVAL_PATH.parent.mkdir(parents=True, exist_ok=True)
        EVAL_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("[triage] shipped configuration, out-of-fold:")
        for q in QUARTERS:
            m = final[q]
            print(f"    {q}: R@10 {m['recall@10']} R@30 {m['recall@30']} R@50 {m['recall@50']} P@30 "
                  f"{m['precision@30']} | score>=50: sel {m['selected']} P {m['precision@thr']} R {m['recall@thr']} "
                  f"F2 {m['f2@thr']}")
        print(f"[triage] Q3 sanity: {out['q3_sanity_check']}")
        print(f"[triage] wrote {EVAL_PATH}")
    print(f"[triage] done in {time.time() - t0:.0f}s; LLM usage {llm.usage}", flush=True)
    return out


# ====================================================================== transparency (decision view)
TRACK_BINS = (0.0, 5.0, 20.0, 35.0, 50.0, 90.0, 100.01)


def track_record(c) -> dict:
    """How often Suva actually wrote up decisions that got a similar score, without hindsight.

    Basis: every train-pool decision decided in 2025 Q4 / 2026 Q1, with the score in its triage row. Those rows
    were written by the out-of-fold models (oof_q4 / oof_q1), i.e. by a model that never saw that quarter's
    list, so the counts are a held-out track record. Decisions with an expert verdict are left out (their score
    is pinned). Slightly optimistic: the score-50 cut was itself chosen on these out-of-fold scores."""
    rows = store.rows(c, """SELECT t.score, t.model, EXISTS(SELECT 1 FROM labels l WHERE l.decision_id = t.id) AS pos
        FROM triage t JOIN decision_pools p ON p.id = t.id AND p.pool = 'train' JOIN decisions d ON d.id = t.id
        WHERE d.decision_date BETWEEN ? AND ?
          AND t.id NOT IN (SELECT id FROM overrides WHERE relevant IS NOT NULL)""",
                      (QUARTERS["2025 Q4"][0], QUARTERS["2026 Q1"][1]))
    rows = [r for r in rows if " oof_q4" in (r["model"] or "") or " oof_q1" in (r["model"] or "")]
    bins = []
    for lo, hi in zip(TRACK_BINS, TRACK_BINS[1:]):
        sel = [r for r in rows if lo <= r["score"] < hi]
        bins.append({"lo": lo, "hi": min(hi, 100.0), "n": len(sel), "listed": sum(r["pos"] for r in sel)})
    listed = sum(r["pos"] for r in rows)
    high = [r for r in rows if r["score"] >= BAND_HIGH]
    return {"quarters": list(QUARTERS), "n": len(rows), "listed": listed, "bins": bins,
            "high": {"n": len(high), "listed": sum(r["pos"] for r in high)},
            "below_medium_listed": sum(r["pos"] for r in rows if r["score"] < BAND_MEDIUM)}


def breakdown(c, decision_id: str) -> dict:
    """Recompute one decision's score from the fitted model, factor by factor, and check it against the stored row.

    logit = intercept + sum(contribution_i), contribution_i = coef_i * (x_i - mean_i) / scale_i, so each
    contribution is how far this feature moves the decision away from the average judgement of the training set;
    score = 100 * sigmoid(logit - t)."""
    row = store.row(c, "SELECT score, band, model FROM triage WHERE id=?", (decision_id,))
    if not row:
        return {"available": False, "reason": "not_scored"}
    loaded = load_bundle()
    if loaded is None:
        return {"available": False, "reason": "no_model"}
    b, cal, sig = loaded
    if not (row["model"] or "").endswith(sig):
        return {"available": False, "reason": "stale"}
    d = store.row(c, "SELECT * FROM decisions WHERE id=?", (decision_id,))
    p = prepare(d)
    p["train"] = bool(store.row(c, "SELECT 1 FROM decision_pools WHERE id=? AND pool='train'", (decision_id,)))
    key = model_key(p)
    m = b[key]
    contrib = m.contributions(p["x"])
    logit = m.logit(p["x"])
    model_score = round(to_score(logit, cal), 2)
    ovr = overrides(c).get(decision_id)
    factors = []
    for i, n in enumerate(m.names):
        typical = float(m.mean[i])
        f = {"key": n, "value": p["x"][n], "typical": round(typical, 4), "weight": round(contrib[n], 3),
             "coef": round(float(m.coef[i]), 3)}
        if n == "log_chars":  # shown as a length in characters, not as a log ratio
            f.update(chars=p["f"]["chars"], typical_chars=int(round(15000.0 * math.exp(typical))))
        factors.append(f)
    factors.sort(key=lambda f: -abs(f["weight"]))
    created = json.loads(MODEL_PATH.read_text(encoding="utf-8")).get("created")
    return {
        "available": True,
        "model": {"key": key, "tag": m.meta.get("tag"), "quarters": m.meta.get("quarters"), "n": m.meta.get("n"),
                  "n_pos": m.meta.get("n_pos"), "q3_examples": m.meta.get("q3_examples"),
                  "overrides": m.meta.get("overrides"), "C": m.meta.get("C"), "created": created, "signature": sig,
                  "version": MODEL_VERSION},
        "intercept": round(m.intercept, 3), "cut": cal["t"], "start_score": round(to_score(m.intercept, cal), 2),
        "logit": round(logit, 3), "model_score": model_score, "score": row["score"], "band": row["band"],
        "bands": {"high": BAND_HIGH, "medium": BAND_MEDIUM},
        "override": None if not ovr else {"relevant": bool(ovr["relevant"]), "score": ovr.get("score")},
        # the stored score is exactly what the factors add up to (unless an expert verdict pinned it)
        "matches": bool(ovr) or abs(model_score - row["score"]) < 0.01,
        "factors": factors,
    }


def fit_only(c) -> str:
    """Fit and save the model bundle (var/triage_model.json) without touching any triage row; no LLM calls."""
    prep, lab, q3ex, ovr, _ = build(c, [], None, use_llm=False)
    b = fit_bundle(prep, lab, q3ex, ovr)
    cal = calibrate(prep, lab, b)
    sig = signature_of(b, cal)
    save_bundle(b, cal, sig)
    print(f"[triage] saved {MODEL_PATH} ({sig})", flush=True)
    return sig


# ====================================================================== public API
def _row_out(c, decision_id: str) -> dict | None:
    r = store.row(c, "SELECT * FROM triage WHERE id=?", (decision_id,))
    if r:
        r["signals"] = json.loads(r["signals"] or "[]")
    return r


def score_decision(c, decision_id: str, force: bool = False) -> dict:
    """Score one decision already in `decisions` (e.g. added by hand in the UI); writes and returns its row."""
    loaded = load_bundle()
    if not force:
        r = _row_out(c, decision_id)
        if r and loaded and (r.get("model") or "").endswith(loaded[2]):
            return r
    d = store.row(c, "SELECT * FROM decisions WHERE id=?", (decision_id,))
    if not d:
        raise KeyError(f"decision {decision_id!r} not in decisions table")
    if loaded is None:  # first use without a pipeline run: fit once (no LLM needed for fitting, ~1 min)
        run(c, pools=[], limit=None, use_llm=False)
        loaded = load_bundle()
    b, cal, sig = loaded
    p = prepare(d)
    p["train"] = bool(store.row(c, "SELECT 1 FROM decision_pools WHERE id=? AND pool='train'", (decision_id,)))
    if p["cand"]:
        try:
            p["llm"] = assess.assess(d)
        except Exception as e:  # noqa: BLE001 - the explanation degrades to the rule-based text
            print(f"LLM failed for {decision_id}: {e}", file=sys.stderr)
            p["llm"] = None
    r = score_prepared(p, b, cal, overrides(c).get(decision_id))
    write_row(c, r, sig, commit=True)
    return _row_out(c, decision_id)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="suva triage", description="Relevance triage of Federal Supreme Court decisions.")
    ap.add_argument("--pool", action="append", choices=list(config.POOLS),
                    help="pool(s) to score (repeatable; default: q2-2026-decided, q2-2026, train)")
    ap.add_argument("--limit", type=int, help="score at most N decisions per pool (newest first; for testing)")
    ap.add_argument("--force", action="store_true", help="rewrite triage rows even if up to date")
    ap.add_argument("--eval", action="store_true", help="cross-quarter evaluation -> results/triage_eval.json")
    ap.add_argument("--id", action="append", help="score single decision id(s) via score_decision")
    ap.add_argument("--no-llm", action="store_true", help="no Apertus calls (rule-based explanations only)")
    ap.add_argument("--fit-only", action="store_true",
                    help="only fit and save var/triage_model.json (no LLM, no triage rows written)")
    a = ap.parse_args(argv)
    c = store.connect()
    if a.fit_only:
        fit_only(c)
        return 0
    if a.id:
        for i in a.id:
            r = score_decision(c, i, force=a.force)
            print(json.dumps({k: r[k] for k in ("id", "score", "band", "explanation_de")}, ensure_ascii=False))
        return 0
    pools = a.pool or ["q2-2026-decided", "q2-2026", "train"]
    run(c, pools, a.limit, a.force, a.eval, use_llm=not a.no_llm)
    return 0
