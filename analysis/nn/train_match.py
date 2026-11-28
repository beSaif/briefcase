"""Time-honest passage matching on the labelled training rulings (for building and testing the relevance score).

Queries : the 220 H2-gated train rulings (2025 Q4: 96, 2026 Q1: 124), labels = Suva's xlsx picks.
Anchors : rulings Suva picked and decided before 2026 (Q3 summary picks + Q4 xlsx picks = 51).
          A Q1 ruling sees all 51; a Q4 ruling sees the 51 minus itself (Q4 is the fold we fit on).
Matching: as in passages_match.py — considerations only, boilerplate skipped, "legal" passages compared,
          bge-m3 embeddings centred per language, CSLS hub correction (k=5) within each quarter.
Outputs : analysis/output/nn_train/features.csv   one row per query ruling: match features + label
          analysis/output/nn_train/evidence.json  per query: top-3 picked rulings with passage pairs (input for the judge)
Run: HF_HUB_OFFLINE=1 uv run --no-project --with sentence-transformers==6.3.0 --with pandas python analysis/nn/train_match.py
"""
import json
import os

import numpy as np
import pandas as pd

import nn_common as N
import passages as P
from passages_prepare import is_boilerplate
from probe_common import json_file_for

OUT_DIR = os.path.join(N.OUT, "nn_train")
SUBSTANTIVE = ("UVG", "UVV", "ATSG", "ATSV", "IVG", "IVV", "MVG", "VVG", "AHVG")
K = 5


def build_passages():
    lab = pd.read_csv(os.path.join(N.OUT, "labels.csv"))
    picks = lab[lab.in_xlsx | lab.in_summaries]
    anchors = picks[picks.decision_date < "2026-01-01"]
    tr = N.train_cases()
    rulings = {}  # case → (json_file, language)
    for r in tr.itertuples():
        rulings[r.case_number] = r.json_file
    for r in anchors.itertuples():
        rulings.setdefault(r.case_number, json_file_for(r.case_number, r.decision_date))
    rows = []
    for cn, jf in rulings.items():
        d = N.load_decision("train", jf)
        for p in P.passages_for(d):
            subst = {a for a in p["articles"] if a.split()[0] in SUBSTANTIVE}
            rows.append({"case_number": cn, "language": d.get("language"), "label": p["label"], "text": p["text"],
                         "interp": p["interp"], "subst": sorted(subst), "boilerplate": is_boilerplate(p),
                         "legal": p["interp"] > 0 or bool(subst)})
    return pd.DataFrame(rows), tr, sorted(anchors.case_number)


def embed(df):
    cache = os.path.join(OUT_DIR, "bge_m3_train_passages.npy")
    if os.path.exists(cache) and len(np.load(cache, mmap_mode="r")) == len(df):
        return np.load(cache)
    import torch
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer("BAAI/bge-m3", device="mps" if torch.backends.mps.is_available() else "cpu")
    m.max_seq_length = 1024
    e = m.encode(df.text.tolist(), batch_size=8, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
    np.save(cache, e)
    return e


def center(x, langs):
    x = x.copy()
    for lg in set(langs):
        x[langs == lg] -= x[langs == lg].mean(axis=0)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def pair_scores(df, X, queries, anchors):
    """legal-pair cosine matrix (queries × anchors) and the passage pair behind each entry; self-pairs = -inf."""
    use = ~df.boilerplate.values
    pos = {c: np.where(use & (df.case_number.values == c))[0] for c in set(queries) | set(anchors)}
    legal = df.legal.values
    S = np.full((len(queries), len(anchors)), -np.inf)
    ev = {}
    for i, q in enumerate(queries):
        qi = pos[q]
        if len(qi) == 0:
            continue
        ql = qi[legal[qi]] if legal[qi].any() else qi
        for j, a in enumerate(anchors):
            if a == q:
                continue
            aj = pos[a]
            if len(aj) == 0:
                continue
            al = aj[legal[aj]] if legal[aj].any() else aj
            s = X[ql] @ X[al].T
            p, r = np.unravel_index(s.argmax(), s.shape)
            S[i, j] = s[p, r]
            ev[(i, j)] = (int(ql[p]), int(al[r]))
    return S, ev


def csls(S):
    F = np.where(np.isfinite(S), S, np.nan)
    rq = np.nanmean(np.sort(np.nan_to_num(F, nan=-9), axis=1)[:, -K:], axis=1)
    ra = np.nanmean(np.sort(np.nan_to_num(F, nan=-9), axis=0)[-K:, :], axis=0)
    return 2 * S - rq[:, None] - ra[None, :]


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    df, tr, anchors = build_passages()
    print(f"{df.case_number.nunique()} rulings, {len(df)} passages ({int(df.boilerplate.sum())} boilerplate); anchors {len(anchors)}")
    X = center(embed(df), df.language.values)
    subst_case = df.groupby("case_number").subst.apply(lambda s: set().union(*map(set, s)))
    lang_case = df.groupby("case_number").language.first()
    feats, evidence = [], {}
    for quarter in ("2025 Q4", "2026 Q1"):
        q = tr[tr.quarter == quarter]
        queries = q.case_number.tolist()
        S, ev = pair_scores(df, X, queries, anchors)
        C = csls(S)
        C[~np.isfinite(S)] = -np.inf
        best = C.argmax(axis=1)
        # mutual: the anchor's best query (within this quarter) is this query
        col_best = np.argmax(np.where(np.isfinite(C), C, -9), axis=0)
        for i, r in enumerate(q.itertuples()):
            j = best[i]
            a = anchors[j]
            pq, pa = ev[(i, j)]
            pair_subst = sorted(set(df.subst.iat[pq]) & set(df.subst.iat[pa]))
            shared = sorted(subst_case.get(r.case_number, set()) & subst_case.get(a, set()))
            top3 = np.argsort(-np.where(np.isfinite(C[i]), C[i], -9))[:3]
            feats.append({
                "case_number": r.case_number, "quarter": quarter, "area": r.area, "outcome": r.outcome,
                "language": r.language, "y": bool(r.in_xlsx),
                "match": a, "match_language": lang_case[a], "csls": float(C[i, j]), "cos": float(S[i, j]),
                "mutual": bool(col_best[j] == i), "pair_shares_article": bool(pair_subst),
                "n_shared_articles": len(shared), "interp_in_pair": int(df.interp.iat[pq] > 0 or df.interp.iat[pa] > 0),
            })
            evidence[r.case_number] = [{
                "anchor": anchors[k], "csls": round(float(C[i, k]), 4),
                "query_passage": {"label": df.label.iat[ev[(i, k)][0]], "text": df.text.iat[ev[(i, k)][0]]},
                "anchor_passage": {"label": df.label.iat[ev[(i, k)][1]], "text": df.text.iat[ev[(i, k)][1]]},
                "shared_articles": sorted(set(df.subst.iat[ev[(i, k)][0]]) & set(df.subst.iat[ev[(i, k)][1]])),
            } for k in top3 if (i, k) in ev]
    f = pd.DataFrame(feats)
    f.to_csv(os.path.join(OUT_DIR, "features.csv"), index=False)
    json.dump(evidence, open(os.path.join(OUT_DIR, "evidence.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f.groupby(["quarter", "y"])[["csls", "mutual", "pair_shares_article"]].mean().round(3))
    print(f"→ {OUT_DIR}/features.csv, evidence.json")


if __name__ == "__main__":
    main()
