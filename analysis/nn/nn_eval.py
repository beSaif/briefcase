"""Evaluate the nearest-neighbour hypothesis on the gated train set, then rank the H2-gated test cases.

Score of a case = mean cosine to its k nearest Suva picks − mean cosine to its k nearest non-picks
(variant "summary": mean cosine to its k nearest Suva summary texts, positives only).

Folds (anchors never include the case itself; summaries of the same case are always excluded):
  Q4→Q1  main, time-honest: Q1/2026 cases scored against Q4/2025 labels + Q3 summary picks + summaries of cases decided before 2026
  Q1→Q4  reverse (uses later anchors, so only a stability check)
Thresholds: chosen per area (UV/MV, IV) to maximise F2 on the anchor fold (leave-one-out scores), then applied unchanged.

Run: uv run --no-project --with pandas --with numpy python analysis/nn/nn_eval.py
"""
import json
import os

import numpy as np
import pandas as pd

import nn_common as N
from probe_common import auc, classification_metrics

K = 5
EMB = np.load(os.path.join(N.NN_OUT, "embeddings.npz"))
IDX = json.load(open(os.path.join(N.NN_OUT, "embeddings_index.json"), encoding="utf-8"))
REPORT = os.path.join(N.OUT, "nn_report.md")
L = []


def emit(s=""):
    print(s)
    L.append(s)


# ---------------- data ----------------
tr = N.train_cases().reset_index(drop=True)
assert [r["case_number"] for r in IDX["train"]["rows"]] == tr.case_number.tolist()
tr["y"] = tr.in_xlsx.astype(bool)
tr["lang"] = [r["language"] for r in IDX["train"]["rows"]]
q3 = IDX["q3"]["rows"]
te = N.test_cases().reset_index(drop=True)
te["lang"] = [r["language"] for r in IDX["test"]["rows"]]
lab = pd.read_csv(os.path.join(N.OUT, "labels.csv")).set_index("case_number")
summ = pd.DataFrame(IDX["summary"]["rows"])
summ["decision_date"] = summ.case_number.map(lab.decision_date)


def views(center):
    """Return dict view → (train, q3, test, summary) matrices, optionally centred per language."""
    out = {}
    for v in ("issue", "chunks"):
        mats = {"train": EMB[f"{v}_train"], "q3": EMB[f"{v}_q3"], "test": EMB[f"{v}_test"]}
        out[v] = mats
    out["issue+chunks"] = {k: _norm(out["issue"][k] + out["chunks"][k]) for k in ("train", "q3", "test")}
    for v in out:
        out[v]["summary"] = EMB["summary"]
    if center:
        langs = {"train": tr.lang.to_numpy(dtype=object), "q3": np.array([r["language"] for r in q3], dtype=object),
                 "test": te.lang.to_numpy(dtype=object), "summary": summ.lang.to_numpy(dtype=object)}
        for v, mats in out.items():
            allv = np.vstack([mats[k] for k in langs])
            alll = np.concatenate([langs[k] for k in langs])
            means = {lg: allv[alll == lg].mean(axis=0) for lg in set(alll)}
            for k in langs:
                mats[k] = _norm(mats[k] - np.stack([means[lg] for lg in langs[k]]))
    return out


def _norm(m):
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def topk_mean(sims, k=K):
    if sims.shape[1] == 0:
        return np.zeros(sims.shape[0])
    k = min(k, sims.shape[1])
    return np.sort(sims, axis=1)[:, -k:].mean(axis=1)


def score(q, q_cases, pos, pos_cases, neg, neg_cases, mode):
    """Cosine kNN score; anchors with the same case number as the query are masked out."""
    def masked(anchors, anchor_cases):
        s = q @ anchors.T
        same = np.array(q_cases, dtype=object)[:, None] == np.array(anchor_cases, dtype=object)[None, :]
        s[same] = -np.inf
        return s
    sp = masked(pos, pos_cases)
    if mode == "summary":
        return topk_mean(sp)
    sn = masked(neg, neg_cases)
    return topk_mean(sp) - topk_mean(sn)


def anchors(mats, fold_mask, mode, before_date):
    """Positive/negative anchor matrices for a fold; mode labelled | summary | both."""
    a = tr[fold_mask]
    pos = [mats["train"][a.index[a.y]], mats["q3"]]
    pos_cases = list(a.case_number[a.y]) + [r["case_number"] for r in q3]
    neg, neg_cases = mats["train"][a.index[~a.y]], list(a.case_number[~a.y])
    s_ok = (summ.decision_date < before_date).values
    if mode == "summary":
        return mats["summary"][s_ok], list(summ.case_number[s_ok]), neg[:0], []
    if mode == "both":
        pos.append(mats["summary"][s_ok])
        pos_cases += list(summ.case_number[s_ok])
    return np.vstack(pos), pos_cases, neg, neg_cases


def area_thresholds(df, s):
    """Per-area threshold maximising F2 on (df, s); returns {area: t}."""
    th = {}
    for area in ("UV/MV", "IV"):
        m = (df.area == area).values
        best = (-1, None)
        for t in np.unique(s[m]):
            pred = np.zeros(len(df), bool)
            pred[m] = s[m] >= t
            for a2, t2 in th.items():  # earlier areas keep their threshold
                m2 = (df.area == a2).values
                pred[m2] = s[m2] >= t2
            f2 = classification_metrics(list(zip(pred[m], df.y.values[m])))["f2"]
            if f2 > best[0]:
                best = (f2, t)
        th[area] = best[1]
    return th


def apply_thresholds(df, s, th):
    pred = np.zeros(len(df), bool)
    for area, t in th.items():
        m = (df.area == area).values
        pred[m] = s[m] >= t
    return pred


def run_fold(mats, mode, anchor_q, eval_q, before_date):
    am, em = (tr.quarter == anchor_q).values, (tr.quarter == eval_q).values
    pos, pc, neg, nc = anchors(mats, am, mode, before_date)
    ev = tr[em]
    s_eval = score(mats["train"][em], list(ev.case_number), pos, pc, neg, nc, mode)
    # leave-one-out scores on the anchor fold, for honest thresholds
    a = tr[am]
    s_anchor = score(mats["train"][am], list(a.case_number), pos, pc, neg, nc, mode)
    th = area_thresholds(a, s_anchor)
    pred = apply_thresholds(ev, s_eval, th)
    m = classification_metrics(list(zip(pred, ev.y)))
    return {
        "AUC": auc(list(zip(s_eval, ev.y))),
        "AUC UV": auc(list(zip(s_eval[(ev.area == 'UV/MV').values], ev.y[ev.area == 'UV/MV']))),
        "AUC IV": auc(list(zip(s_eval[(ev.area == 'IV').values], ev.y[ev.area == 'IV']))),
        "F2": m["f2"], "P": m["precision"], "R": m["recall"], "yes": m["tp"] + m["fp"],
    }


def rules_on(q):
    ev = tr[tr.quarter == q]
    pred = (ev.area == "UV/MV") | (ev.outcome != "dismissed")
    return classification_metrics(list(zip(pred, ev.y)))


def language_bias(mats):
    x, lg = mats["train"], tr.lang.to_numpy(dtype=object)
    s = x @ x.T
    np.fill_diagonal(s, np.nan)
    same = lg[:, None] == lg[None, :]
    return np.nanmean(s[same]), np.nanmean(s[~same])


def main():
    emit("# Nearest-neighbour hypothesis: does a ruling look like what Suva picked before?")
    emit("")
    emit(f"Model: {IDX['model']} (multilingual DE/FR/IT, run locally on {IDX['device']}). k = {K}. "
         f"Gated train: {len(tr)} cases, {int(tr.y.sum())} picks (Q4/25: {int(tr[tr.quarter == '2025 Q4'].y.sum())}, "
         f"Q1/26: {int(tr[tr.quarter == '2026 Q1'].y.sum())}).")
    emit("")
    emit("## Language bias (mean cosine between train cases)")
    emit("")
    emit("| view | centred | same language | different language |")
    emit("|---|---|---:|---:|")
    for center in (False, True):
        V = views(center)
        for v in ("issue", "chunks"):
            a, b = language_bias(V[v])
            emit(f"| {v} | {'yes' if center else 'no'} | {a:.3f} | {b:.3f} |")

    r1, r4 = rules_on("2026 Q1"), rules_on("2025 Q4")
    emit("")
    emit("## Results")
    emit("")
    emit(f"Rules baseline (UV on the merits + IV not dismissed): Q1/26 F2 {r1['f2']:.3f} (P {r1['precision']:.2f}, R {r1['recall']:.2f}); "
         f"Q4/25 F2 {r4['f2']:.3f}. AUC 0.5 = coin flip.")
    emit("")
    emit("| view | centred | anchors | Q4→Q1 AUC | AUC UV | AUC IV | F2 (P/R, yes) | Q1→Q4 AUC | AUC UV | AUC IV | F2 |")
    emit("|---|---|---|---:|---:|---:|---|---:|---:|---:|---:|")
    results = []
    for center in (False, True):
        V = views(center)
        for v in ("issue", "chunks", "issue+chunks"):
            for mode in ("labelled", "summary", "both"):
                a = run_fold(V[v], mode, "2025 Q4", "2026 Q1", "2026-01-01")
                b = run_fold(V[v], mode, "2026 Q1", "2025 Q4", "2025-10-01")
                results.append((v, center, mode, a, b))
                f = lambda x: "–" if x is None else f"{x:.3f}"  # noqa: E731
                emit(f"| {v} | {'yes' if center else 'no'} | {mode} | {f(a['AUC'])} | {f(a['AUC UV'])} | {f(a['AUC IV'])} | "
                     f"{a['F2']:.3f} ({a['P']:.2f}/{a['R']:.2f}, {a['yes']}) | {f(b['AUC'])} | {f(b['AUC UV'])} | {f(b['AUC IV'])} | {b['F2']:.3f} |")

    # pick the variant with the best mean within-area AUC on the honest fold
    def key(r):
        a = r[3]
        return np.nanmean([a["AUC UV"] or np.nan, a["AUC IV"] or np.nan])
    best = max(results, key=key)
    v, center, mode = best[:3]
    emit("")
    emit(f"Best variant on Q4→Q1 (mean of within-area AUCs): **{v}, centred={center}, anchors={mode}**.")
    predict_test(views(center)[v], mode, v, center)

    with open(REPORT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"→ {REPORT}")


def predict_test(mats, mode, view, center):
    """Rank the H2 test cases with all labelled anchors; explain each score by its nearest pick and non-pick."""
    allm = np.ones(len(tr), bool)
    pos, pc, neg, nc = anchors(mats, allm, mode, "2099-01-01")
    s_train = score(mats["train"], list(tr.case_number), pos, pc, neg, nc, mode)
    th = area_thresholds(tr, s_train)
    s = score(mats["test"], list(te.case_number), pos, pc, neg, nc, mode)
    pred = apply_thresholds(te, s, th)
    sp, sn = mats["test"] @ pos.T, (mats["test"] @ neg.T if len(nc) else None)
    rows = []
    for i, r in enumerate(te.itertuples()):
        j = int(np.argmax(sp[i]))
        row = {"case_number": r.case_number, "json_file": r.json_file, "area": r.area, "language": r.lang,
               "outcome": r.outcome, "nn_score": round(float(s[i]), 4), "predicted_relevant": bool(pred[i]),
               "nearest_pick": pc[j], "nearest_pick_sim": round(float(sp[i, j]), 3)}
        if sn is not None:
            k = int(np.argmax(sn[i]))
            row.update({"nearest_nonpick": nc[k], "nearest_nonpick_sim": round(float(sn[i, k]), 3)})
        rows.append(row)
    out = pd.DataFrame(rows).sort_values("nn_score", ascending=False)
    path = os.path.join(N.NN_OUT, f"test_{N.TEST_SPLIT}_ranked.csv")
    out.to_csv(path, index=False)
    emit("")
    emit(f"## Test set ({N.TEST_SPLIT}, {len(te)} H2 cases): {view}, centred={center}, anchors={mode}")
    emit("")
    emit(f"Thresholds (chosen on all 220 train cases, leave-one-out): "
         + ", ".join(f"{a} ≥ {t:.4f}" for a, t in th.items())
         + f". Predicted relevant: {int(pred.sum())} (UV/MV {int(pred[(te.area == 'UV/MV').values].sum())}, "
           f"IV {int(pred[(te.area == 'IV').values].sum())}).")
    emit(f"Ranked list with nearest pick / non-pick per case: `{os.path.relpath(path, N.OUT)}`")
    emit("")
    emit("Top 15:")
    emit("")
    emit("| case | area | lang | score | relevant | nearest pick (sim) | nearest non-pick (sim) |")
    emit("|---|---|---|---:|---|---|---|")
    for r in out.head(15).itertuples():
        emit(f"| {r.case_number} | {r.area} | {r.language} | {r.nn_score:.3f} | {'yes' if r.predicted_relevant else 'no'} | "
             f"{r.nearest_pick} ({r.nearest_pick_sim}) | {getattr(r, 'nearest_nonpick', '–')} ({getattr(r, 'nearest_nonpick_sim', '–')}) |")


if __name__ == "__main__":
    main()
