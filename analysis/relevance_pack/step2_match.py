"""Step 2: passage matching to Suva's earlier picks (the evidence the judge reads; NOT a score feature).

Each ruling's legal passages (considerations only, boilerplate skipped, "legal" = interpretation marker or a
substantive article) are compared with the passages of rulings Suva picked, with bge-m3 embeddings centred per
language and a CSLS hub correction (k=5). Time-honest anchor sets:
  train: picks decided before 2026 (Q3 summaries + Q4 xlsx); a Q4 ruling never sees itself
  test : every pick (xlsx Q4/2025 + Q1/2026 and the example summaries)
Output: output/evidence_<split>.json  {case_number: [top-3 picks with csls, both passages, shared articles]}
Run: HF_HUB_OFFLINE=1 uv run --no-project --with sentence-transformers==6.3.0 --with pandas \
       python analysis/relevance_pack/step2_match.py --split train|test
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

import config as C
import data as D
import passages as P


def passage_table(rulings):
    rows = []
    for cn, split, jf in rulings:
        if not os.path.exists(os.path.join(C.DATA, split, "decisions", jf)):
            print(f"  skip {cn}: no decision file in {split}")
            continue
        d = D.load_decision(split, jf)
        for p in P.passages_for(d):
            subst = sorted(a for a in p["articles"] if a.split()[0] in C.SUBSTANTIVE_LAWS)
            rows.append({"case_number": cn, "language": d.get("language"), "label": p["label"], "text": p["text"],
                         "interp": p["interp"], "subst": subst, "boilerplate": p["boilerplate"],
                         "legal": p["interp"] > 0 or bool(subst)})
    return pd.DataFrame(rows)


def embed(texts):
    import torch
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(C.EMBEDDER, device="mps" if torch.backends.mps.is_available() else "cpu")
    m.max_seq_length = 1024
    return m.encode(texts, batch_size=8, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)


def centre(x, langs):
    x = x.copy()
    for lg in set(langs):
        x[langs == lg] -= x[langs == lg].mean(axis=0)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def pair_scores(df, X, queries, anchors):
    """Best legal-passage cosine per (query, anchor) and the passage pair behind it; a ruling never matches itself."""
    use, legal = ~df.boilerplate.values, df.legal.values
    pos = {c: np.where(use & (df.case_number.values == c))[0] for c in set(queries) | set(anchors)}
    S = np.full((len(queries), len(anchors)), -np.inf)
    ev = {}
    for i, q in enumerate(queries):
        qi = pos[q]
        if len(qi) == 0:
            continue
        ql = qi[legal[qi]] if legal[qi].any() else qi
        for j, a in enumerate(anchors):
            aj = pos[a]
            if a == q or len(aj) == 0:
                continue
            al = aj[legal[aj]] if legal[aj].any() else aj
            s = X[ql] @ X[al].T
            p, r = np.unravel_index(s.argmax(), s.shape)
            S[i, j] = s[p, r]
            ev[(i, j)] = (int(ql[p]), int(al[r]))
    return S, ev


def csls(S):
    F = np.nan_to_num(np.where(np.isfinite(S), S, np.nan), nan=-9)
    rq = np.sort(F, axis=1)[:, -C.CSLS_K:].mean(axis=1)
    ra = np.sort(F, axis=0)[-C.CSLS_K:, :].mean(axis=0)
    out = 2 * S - rq[:, None] - ra[None, :]
    out[~np.isfinite(S)] = -np.inf
    return out


def evidence_for(df, X, queries, anchors):
    S, ev = pair_scores(df, X, queries, anchors)
    Cm = csls(S)
    out = {}
    for i, q in enumerate(queries):
        top = np.argsort(-np.where(np.isfinite(Cm[i]), Cm[i], -9))[:3]
        out[q] = [{"anchor": anchors[k], "csls": round(float(Cm[i, k]), 4),
                   "query_passage": {"label": df.label.iat[ev[(i, k)][0]], "text": df.text.iat[ev[(i, k)][0]]},
                   "anchor_passage": {"label": df.label.iat[ev[(i, k)][1]], "text": df.text.iat[ev[(i, k)][1]]},
                   "shared_articles": sorted(set(df.subst.iat[ev[(i, k)][0]]) & set(df.subst.iat[ev[(i, k)][1]]))}
                  for k in top if (i, k) in ev]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("train", "test"), required=True)
    a = ap.parse_args()
    pk = D.picks()
    q = D.cases(a.split)
    if a.split == "train":
        pk = pk[pk.decision_date < "2026-01-01"]
    anchors = sorted(pk.case_number.unique())
    rulings = {r.case_number: (r.case_number, r.split, r.json_file) for r in q.itertuples()}
    for r in pk.itertuples():
        rulings.setdefault(r.case_number, (r.case_number, C.TRAIN_SPLIT, r.json_file))
    df = passage_table(rulings.values())
    print(f"{df.case_number.nunique()} rulings, {len(df)} passages; {len(anchors)} picks as anchors")
    X = centre(embed(df.text.tolist()), df.language.values)
    evidence = {}
    groups = [g for _, g in q.groupby("quarter")] if a.split == "train" else [q]  # CSLS within each quarter, as fitted
    for g in groups:
        evidence.update(evidence_for(df, X, g.case_number.tolist(), anchors))
    path = os.path.join(C.OUTPUT, f"evidence_{a.split}.json")
    json.dump(evidence, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{sum(1 for v in evidence.values() if v)} of {len(evidence)} rulings matched → {path}")


if __name__ == "__main__":
    main()
