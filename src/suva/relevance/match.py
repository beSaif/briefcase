"""Step 2: passage matching to Suva's picks (the evidence the judge reads; not a score feature).

Legal passages (considerations only, boilerplate skipped, "legal" = interpretation marker or a substantive article)
are compared with the passages of rulings Suva picked: bge-m3 embeddings centred per language, CSLS hub correction
(k = 5), within each scoring group. Same logic as analysis/relevance_pack/step2_match.py.
Needs the optional extra: `uv sync --extra relevance` (torch + sentence-transformers); imported lazily.
"""
from __future__ import annotations

import numpy as np

from . import passages as P

EMBEDDER = "BAAI/bge-m3"
CSLS_K = 5
SUBSTANTIVE = ("UVG", "UVV", "ATSG", "ATSV", "IVG", "IVV", "MVG", "VVG", "AHVG")
_model = None


def available() -> bool:
    try:
        import sentence_transformers  # noqa: F401
        import torch  # noqa: F401
    except ImportError:
        return False
    return True


def passage_rows(d: dict) -> list[dict]:
    out = []
    for p in P.passages_for(d):
        subst = sorted(a for a in p["articles"] if a.split()[0] in SUBSTANTIVE)
        out.append({"case_number": d["case_number"], "language": d.get("language"), "label": p["label"], "text": p["text"],
                    "subst": subst, "boilerplate": p["boilerplate"], "legal": p["interp"] > 0 or bool(subst)})
    return out


def embed(texts: list[str]) -> np.ndarray:
    global _model
    if _model is None:
        if not available():
            raise RuntimeError("passage matching needs the optional extra: uv sync --extra relevance")
        import torch
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(EMBEDDER, device="mps" if torch.backends.mps.is_available() else "cpu")
        _model.max_seq_length = 1024
    return _model.encode(texts, batch_size=8, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)


def _centre(x: np.ndarray, langs: np.ndarray) -> np.ndarray:
    x = x.copy()
    for lg in set(langs):
        x[langs == lg] -= x[langs == lg].mean(axis=0)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def _csls(S: np.ndarray) -> np.ndarray:
    F = np.nan_to_num(np.where(np.isfinite(S), S, np.nan), nan=-9)
    rq = np.sort(F, axis=1)[:, -CSLS_K:].mean(axis=1)
    ra = np.sort(F, axis=0)[-CSLS_K:, :].mean(axis=0)
    out = 2 * S - rq[:, None] - ra[None, :]
    out[~np.isfinite(S)] = -np.inf
    return out


def evidence(rows: list[dict], groups: list[list[str]], anchors: list[str]) -> dict[str, list[dict]]:
    """rows: passage_rows of every query and anchor ruling. groups: lists of query case numbers (CSLS is computed
    within each group, e.g. per quarter). Returns {case_number: top-3 picks with csls, both passages, shared articles}."""
    X = _centre(embed([r["text"] for r in rows]), np.array([r["language"] or "" for r in rows]))
    use = ~np.array([r["boilerplate"] for r in rows], bool)
    legal = np.array([r["legal"] for r in rows], bool)
    cases = np.array([r["case_number"] for r in rows])
    out = {}
    for queries in groups:
        pos = {c: np.where(use & (cases == c))[0] for c in set(queries) | set(anchors)}
        S = np.full((len(queries), len(anchors)), -np.inf)
        pairs = {}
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
                pairs[(i, j)] = (int(ql[p]), int(al[r]))
        C = _csls(S)
        for i, q in enumerate(queries):
            top = np.argsort(-np.where(np.isfinite(C[i]), C[i], -9))[:3]
            out[q] = [{"anchor": anchors[k], "csls": round(float(C[i, k]), 4),
                       "query_passage": {"label": rows[pairs[(i, k)][0]]["label"], "text": rows[pairs[(i, k)][0]]["text"]},
                       "anchor_passage": {"label": rows[pairs[(i, k)][1]]["label"], "text": rows[pairs[(i, k)][1]]["text"]},
                       "shared_articles": sorted(set(rows[pairs[(i, k)][0]]["subst"]) & set(rows[pairs[(i, k)][1]]["subst"]))}
                      for k in top if (i, k) in pairs]
    return out
