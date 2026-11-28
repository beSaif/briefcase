"""Passage-level matching: 98 H2 test rulings vs the 55 rulings Suva picked and summarised (considerations only).

For every (test ruling, picked ruling) pair, over non-boilerplate passages, with embeddings centred per language:
  best_pair   highest cosine between any passage of the test ruling and any passage of the picked ruling
  legal_pair  the same, restricted to "legal" passages on both sides: interpretation markers or substantive article refs
              (falls back to best_pair when a ruling has no legal passage)
  csls        legal_pair corrected for hubs (CSLS, k=5): 2·s − mean top-k of the test row − mean top-k of the anchor column
  shared      substantive article references both rulings cite (UVG, UVV, ATSG, IVG, IVV, MVG, VVG, AHVG; FR/IT mapped)
The match for a test ruling = the picked ruling with the highest csls; the evidence = the passage pair behind legal_pair.

Label-free checks (no relevance labels exist for the test set): hubness, same-language bias, Inkling vs bge-m3 agreement.
Run: uv run --no-project --with huggingface_hub==2.5.0 --with pandas python analysis/nn/passages_match.py
"""
import json
import os
from collections import Counter

import numpy as np
import pandas as pd

import nn_common as N

REPO_ID = "abby3017/suva-inkling-embed-inputs"
PREFIX = "embeddings/inkling-2-mini-passages"
DIR = os.path.join(N.OUT, "nn_passages")
REPORT = os.path.join(N.OUT, "nn_passages_report.md")
SUBSTANTIVE = ("UVG", "UVV", "ATSG", "ATSV", "IVG", "IVV", "MVG", "VVG", "AHVG")
K = 5
L = []


def emit(s=""):
    print(s)
    L.append(s)


def load():
    df = pd.DataFrame([json.loads(x) for x in open(os.path.join(DIR, "passages.jsonl"), encoding="utf-8")])
    df["subst"] = df.articles.apply(lambda a: {x for x in a if x.split()[0] in SUBSTANTIVE})
    df["legal"] = (df.interp > 0) | (df.subst.apply(len) > 0)
    emb = {}
    from huggingface_hub import hf_hub_download
    p = hf_hub_download(REPO_ID, f"{PREFIX}/embeddings.npz", repo_type="dataset", local_dir=DIR)
    m = json.load(open(hf_hub_download(REPO_ID, f"{PREFIX}/meta.json", repo_type="dataset", local_dir=DIR), encoding="utf-8"))
    assert m["ids"] == df.id.tolist(), "passage order differs from Inkling embeddings"
    emb["Inkling middle layer"] = np.load(p)["mean_mid"]
    ids = json.load(open(os.path.join(DIR, "bge_m3_passages_ids.json")))
    assert ids == df.id.tolist(), "passage order differs from bge-m3 embeddings"
    emb["bge-m3"] = np.load(os.path.join(DIR, "bge_m3_passages.npy"))
    return df, emb, m


def center(x, langs):
    x = x.copy()
    for lg in set(langs):
        x[langs == lg] -= x[langs == lg].mean(axis=0)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def topk_mean(a, axis):
    return np.sort(a, axis=axis).take(range(-K, 0), axis=axis).mean(axis=axis)


def match(df, X):
    use = ~df.boilerplate.values
    tests = sorted(df[df.kind == "test"].case_number.unique())
    anchors = sorted(df[df.kind == "anchor"].case_number.unique())
    idx = {(k, c): np.where(use & (df.kind.values == k) & (df.case_number.values == c))[0]
           for k, cs in (("test", tests), ("anchor", anchors)) for c in cs}
    legal = df.legal.values
    best = np.full((len(tests), len(anchors)), -1.0)
    leg = np.full_like(best, -1.0)
    ev = {}
    for i, t in enumerate(tests):
        ti = idx[("test", t)]
        tl = ti[legal[ti]] if legal[ti].any() else ti
        for j, a in enumerate(anchors):
            aj = idx[("anchor", a)]
            if len(ti) == 0 or len(aj) == 0:
                continue
            best[i, j] = (X[ti] @ X[aj].T).max()
            al = aj[legal[aj]] if legal[aj].any() else aj
            s = X[tl] @ X[al].T
            p, q = np.unravel_index(s.argmax(), s.shape)
            leg[i, j] = s[p, q]
            ev[(i, j)] = (tl[p], al[q])
    csls = 2 * leg - topk_mean(leg, 1)[:, None] - topk_mean(leg, 0)[None, :]
    return tests, anchors, best, leg, csls, ev


def hub_stats(choice, anchors):
    c = Counter(anchors[k] for k in choice)
    return len(c), sum(n for _, n in c.most_common(3)) / len(choice), c.most_common(3)


def main():
    df, emb, meta = load()
    langs = df.language.values
    case_lang = df.groupby("case_number").language.first()
    subst_by_case = df.groupby("case_number").subst.apply(lambda s: set().union(*s))
    emit("# Passage-level matching: 98 test rulings vs the 55 rulings Suva picked")
    emit("")
    emit(f"Considerations only, split at the numbered considerations: {int((df.kind == 'test').sum())} test passages, "
         f"{int((df.kind == 'anchor').sum())} passages from the picked rulings; {int(df.boilerplate.sum())} boilerplate passages "
         "(E. 1 admissibility / standard of review, short cost passages) are embedded but not matched. "
         f"\"Legal\" passages carry interpretation markers or substantive article references: {int(df[~df.boilerplate].legal.sum())} "
         f"of {int((~df.boilerplate).sum())}. Embeddings centred per language. Inkling: {meta['model']}, middle layer "
         f"(hidden state {meta['mid_index']} of {meta['n_hidden_states']}), {meta['seconds_embedding']} s, peak GPU {meta['peak_gpu_gb']} GB.")
    emit("")
    emit("**No relevance labels exist for these 98 rulings.** The checks below are label-free; they show whether the matching "
         "spreads over the picked rulings and ignores language, not whether a ruling is relevant.")
    emit("")
    emit("## 1. Does the matching still collapse onto hubs?")
    emit("")
    emit("| embedding | score | different picked rulings chosen (of 55) | rulings taken by the 3 biggest hubs | biggest hubs | nearest in same language |")
    emit("|---|---|---:|---:|---|---:|")
    res = {}
    for name, X in emb.items():
        Xc = center(X, langs)
        tests, anchors, best, leg, csls, ev = match(df, Xc)
        res[name] = (tests, anchors, best, leg, csls, ev, Xc)
        for sname, S in (("best passage pair", best), ("best legal pair", leg), ("legal pair + hub correction (CSLS)", csls)):
            ch = S.argmax(1)
            d, share, top = hub_stats(ch, anchors)
            same = np.mean([case_lang[anchors[k]] == case_lang[t] for t, k in zip(tests, ch)])
            emit(f"| {name} | {sname} | {d} | {share:.0%} | " + ", ".join(f"{a} ({n})" for a, n in top) + f" | {same:.0%} |")
    emit("")
    emit("Reference from the previous run (header + facts + operative part vs. summary text): 4–7 different summaries chosen, "
         "the 3 biggest hubs took 90–98% of the rulings.")

    ink, bge = res["Inkling middle layer"], res["bge-m3"]
    tests, anchors = ink[0], ink[1]
    ci, cb = ink[4].argmax(1), bge[4].argmax(1)
    emit("")
    emit("## 2. Do the two models agree?")
    emit("")
    agree = float(np.mean(ci == cb))
    top5 = float(np.mean([cb[i] in np.argsort(-ink[4][i])[:5] for i in range(len(tests))]))
    emit(f"Same nearest picked ruling (CSLS): {agree:.0%}. bge-m3's choice is among Inkling's top 5: {top5:.0%}. "
         "(Previous run: 3% agreement.)")

    # per test ruling: match, score, evidence, shared articles
    rows = []
    for i, t in enumerate(tests):
        j = ci[i]
        a = anchors[j]
        p, q = ink[5][(i, j)]
        order = np.argsort(-ink[4][i])
        shared = sorted(subst_by_case.get(t, set()) & subst_by_case.get(a, set()))
        rows.append({
            "case_number": t, "language": case_lang[t], "match": a, "match_language": case_lang[a],
            "csls": round(float(ink[4][i, j]), 4), "legal_pair_cos": round(float(ink[3][i, j]), 4),
            "second": anchors[order[1]], "second_csls": round(float(ink[4][i, order[1]]), 4),
            "evidence_test": f"{df.label.iat[p]}: {df.text.iat[p][:220]}", "evidence_match": f"{df.label.iat[q]}: {df.text.iat[q][:220]}",
            "evidence_articles": ", ".join(sorted(df.subst.iat[p] & df.subst.iat[q])),
            "shared_articles": ", ".join(shared[:8]), "n_shared_articles": len(shared),
            "bge_match": anchors[cb[i]], "models_agree": bool(ci[i] == cb[i]),
        })
    out = pd.DataFrame(rows).sort_values("csls", ascending=False)
    path = os.path.join(DIR, "test_matches.csv")
    out.to_csv(path, index=False)

    # "near": a ruling's best match always ranks high among all pairs (it is a maximum over 55), so a percentile cut
    # counts almost everything. Use two stricter, standard criteria instead.
    S = ink[4]
    mutual = np.array([S[:, ci[i]].argmax() == i for i in range(len(tests))])
    pos = S[np.arange(len(tests)), ci] > 0
    out["mutual_nn"] = out.case_number.map(dict(zip(tests, mutual)))
    out["csls_positive"] = out.csls > 0
    out.to_csv(path, index=False)
    n_de, n_fr = (pd.Series([case_lang[t] for t in tests]) == "de").mean(), (pd.Series([case_lang[t] for t in tests]) == "fr").mean()
    a_de = np.mean([case_lang[a] == "de" for a in anchors])
    a_fr = np.mean([case_lang[a] == "fr" for a in anchors])
    emit("")
    emit("## 3. How many of the 98 sit near a picked ruling?")
    emit("")
    emit(f"- **CSLS > 0** (the pair is closer than both rulings' usual neighbours): **{int(pos.sum())} of 98**.")
    emit(f"- **Mutual nearest neighbours** (the picked ruling's best test match is this ruling too): **{int(mutual.sum())} of 98**.")
    emit(f"- Both: {int((pos & mutual).sum())}. Of those, {int((pos & mutual & (out.set_index('case_number').loc[tests].n_shared_articles.values > 0)).sum())} "
         "also share a substantive article with their match.")
    emit(f"- Matches share at least one substantive article in {int((out.n_shared_articles > 0).sum())} of 98 cases; "
         f"the matched passage pair itself cites the same article in {int((out.evidence_articles != '').sum())}.")
    emit("")
    emit(f"Language: if language played no role, about {n_de * a_de + n_fr * a_fr:.0%} of matches would be in the same language "
         f"(test rulings {n_de:.0%} German, picked rulings {a_de:.0%} German). Inkling's 71% and bge-m3's 81% after centring "
         "show a remaining same-language pull.")
    for title, part in (("Strongest 12 matches", out.head(12)), ("Weakest 8 matches", out.tail(8))):
        emit("")
        emit(f"### {title}")
        emit("")
        emit("| ruling | lang | picked ruling | CSLS | passage pair | shared articles | bge-m3 agrees |")
        emit("|---|---|---|---:|---|---|---|")
        for r in part.itertuples():
            emit(f"| {r.case_number} | {r.language} | {r.match} ({r.match_language}) | {r.csls:.3f} | "
                 f"{r.evidence_test.split(':')[0]} ↔ {r.evidence_match.split(':')[0]} | {r.shared_articles or '–'} | {'yes' if r.models_agree else 'no'} |")
    emit("")
    emit(f"Full table with passage excerpts: `{os.path.relpath(path, N.OUT)}`")
    with open(REPORT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"→ {REPORT}")


if __name__ == "__main__":
    main()
