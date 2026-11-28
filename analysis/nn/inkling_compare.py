"""Compare the 98 H2 test rulings with Suva's 55 summaries: Inkling-2-Mini (HF Jobs) vs bge-m3 (local), DE vs FR.

Inputs : analysis/output/nn_inkling/inputs.jsonl (inkling_prepare.py)
         Inkling embeddings downloaded from datasets/abby3017/suva-inkling-embed-inputs/embeddings/inkling-2-mini/
         bge-m3 embeddings of the same texts, computed here locally (offline, cached weights) and cached to nn_inkling/
Outputs: analysis/output/nn_inkling_report.md, nn_inkling/test_vs_summaries.csv

Checks:
  translation retrieval  each summary's DE version vs all FR versions (and back): is its own translation the nearest?
                         label-free test of whether the model puts German and French in one space
  language pull          mean cosine of German / French rulings to the DE / FR summary versions
  consistency            does a ruling get the same nearest summary case against the DE versions and the FR versions?
  per-language centring  subtract each language's mean vector (as in nn_eval.py) and repeat
  nearest summary        top-3 summaries per test ruling, best-match cosine spread, Inkling vs bge-m3 agreement
Run: uv run --no-project --with huggingface_hub==2.5.0 --with sentence-transformers==6.3.0 --with pandas python analysis/nn/inkling_compare.py
"""
import json
import os

import numpy as np
import pandas as pd

import nn_common as N

REPO_ID = "abby3017/suva-inkling-embed-inputs"
DIR = os.path.join(N.OUT, "nn_inkling")
REPORT = os.path.join(N.OUT, "nn_inkling_report.md")
L = []


def emit(s=""):
    print(s)
    L.append(s)


def load_inputs():
    rows = [json.loads(x) for x in open(os.path.join(DIR, "inputs.jsonl"), encoding="utf-8")]
    return pd.DataFrame(rows)


def inkling_embeddings(ids):
    from huggingface_hub import hf_hub_download
    p = hf_hub_download(REPO_ID, "embeddings/inkling-2-mini/embeddings.npz", repo_type="dataset", local_dir=DIR)
    m = hf_hub_download(REPO_ID, "embeddings/inkling-2-mini/meta.json", repo_type="dataset", local_dir=DIR)
    meta = json.load(open(m, encoding="utf-8"))
    assert meta["ids"] == ids, "row order differs between inputs.jsonl and the Inkling embeddings"
    arr = np.load(p)
    return {f"inkling:{k}": arr[k] for k in arr.files}, meta


def bge_embeddings(texts):
    cache = os.path.join(DIR, "bge_m3_same_inputs.npy")
    if os.path.exists(cache):
        return np.load(cache)
    os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("BAAI/bge-m3", device="mps" if torch.backends.mps.is_available() else "cpu")
    model.max_seq_length = 8192  # header+facts+dispositive is ≤ ~8k chars, so nothing is cut
    e = model.encode(list(texts), batch_size=4, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
    np.save(cache, e)
    return e


def center(x, langs):
    x = x.copy()
    for lg in set(langs):
        m = langs == lg
        x[m] -= x[m].mean(axis=0)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def translation_retrieval(S, s):
    """Share of summaries whose own translation is the nearest text in the other language."""
    de, fr = s[s.language == "de"], s[s.language == "fr"]
    common = sorted(set(de.case_number) & set(fr.case_number))
    D = S[de.set_index("case_number").loc[common, "row"].values]
    F = S[fr.set_index("case_number").loc[common, "row"].values]
    sim = D @ F.T
    de2fr = (sim.argmax(axis=1) == np.arange(len(common))).mean()
    fr2de = (sim.argmax(axis=0) == np.arange(len(common))).mean()
    own = np.diag(sim).mean()
    other = (sim.sum() - np.trace(sim)) / (sim.size - len(common))
    return de2fr, fr2de, own, other


def analyse(name, X, df):
    t = df[df.kind == "test"]
    s = df[df.kind == "summary"]
    T, S = X[t.row.values], X  # S indexed by global row
    res = {"name": name}
    res["de2fr"], res["fr2de"], res["own"], res["other"] = translation_retrieval(S, s)
    # language pull: mean cosine of rulings (by language) to DE / FR summary versions
    sd, sf = s[s.language == "de"], s[s.language == "fr"]
    for tl in ("de", "fr"):
        tt = t[t.language == tl]
        res[f"{tl}->DE"] = float((X[tt.row.values] @ X[sd.row.values].T).mean())
        res[f"{tl}->FR"] = float((X[tt.row.values] @ X[sf.row.values].T).mean())
    # nearest summary against all 110: same language as the ruling?
    allsim = T @ X[s.row.values].T
    best = allsim.argmax(axis=1)
    res["own_lang_nearest"] = float((s.language.values[best] == t.language.values).mean())
    # consistency: nearest case among DE versions == nearest case among FR versions
    simd, simf = T @ X[sd.row.values].T, T @ X[sf.row.values].T
    nd, nf = sd.case_number.values[simd.argmax(axis=1)], sf.case_number.values[simf.argmax(axis=1)]
    res["consistent"] = float((nd == nf).mean())
    res["best_cos_median"] = float(np.median(allsim.max(axis=1)))
    res["best_cos_iqr"] = (float(np.percentile(allsim.max(axis=1), 25)), float(np.percentile(allsim.max(axis=1), 75)))
    res["nearest_case"] = s.case_number.values[best]
    res["nearest_lang"] = s.language.values[best]
    res["best_cos"] = allsim.max(axis=1)
    res["top3"] = [", ".join(f"{s.case_number.values[j]}/{s.language.values[j]} ({allsim[i, j]:.3f})"
                             for j in np.argsort(-allsim[i])[:3]) for i in range(len(t))]
    res["nearest_case_de"], res["nearest_case_fr"] = nd, nf
    return res


def main():
    df = load_inputs()
    df["row"] = np.arange(len(df))
    langs = df.language.values
    variants, meta = inkling_embeddings(df.id.tolist())
    variants["bge-m3"] = bge_embeddings(df.text.values)
    results = []
    for name, X in variants.items():
        results.append(analyse(name, X, df))
        results.append(analyse(name + " (centred)", center(X, langs), df))

    t = df[df.kind == "test"]
    emit("# Inkling-2-Mini vs bge-m3: 98 H2 test rulings vs Suva's 55 summaries")
    emit("")
    emit(f"Rulings: header + facts + dispositive ({int((t.language == 'de').sum())} German, {int((t.language == 'fr').sum())} French). "
         f"Summaries: 55 cases × DE + FR = {int((df.kind == 'summary').sum())} texts. "
         f"Inkling: `{meta['model']}` on HF Jobs, {meta['n_hidden_states']} hidden states, mid index {meta['mid_index']}, "
         f"{meta['seconds_embedding']} s for all texts, peak GPU {meta['peak_gpu_gb']} GB. "
         "Inkling poolings: mean_last / mean_mid = mean over the text tokens of the last / middle layer; "
         "eol_last = final token after a one-line instruction in the text's language.")
    emit("")
    emit("**No labels are used here.** The similarities show what each ruling resembles, not whether it is relevant.")
    emit("")
    emit("## 1. Do German and French land in one space? (label-free checks)")
    emit("")
    emit("| embedding | DE summary finds its FR translation | FR finds DE | cos to own translation | cos to other summaries | "
         "German rulings → DE / FR summaries | French rulings → DE / FR | nearest summary in ruling's language | same nearest case via DE vs FR versions |")
    emit("|---|---:|---:|---:|---:|---|---|---:|---:|")
    for r in results:
        emit(f"| {r['name']} | {r['de2fr']:.0%} | {r['fr2de']:.0%} | {r['own']:.3f} | {r['other']:.3f} | "
             f"{r['de->DE']:.3f} / {r['de->FR']:.3f} | {r['fr->DE']:.3f} / {r['fr->FR']:.3f} | {r['own_lang_nearest']:.0%} | {r['consistent']:.0%} |")
    emit("")
    emit("Reading: a good multilingual embedding finds the own translation ~100% of the time, gives similar DE/FR values "
         "per row, and its nearest-summary choice does not depend on the summary's language (high consistency, "
         "nearest-in-own-language near the 50% you'd expect without a language pull).")

    emit("")
    emit("## 1b. Hubness: do the rulings spread over the summaries, or collapse onto a few?")
    emit("")
    emit("| embedding | distinct nearest summaries (of 55) | rulings taken by the 3 biggest hubs | biggest hubs (rulings) |")
    emit("|---|---:|---:|---|")
    for r in results:
        from collections import Counter
        c = Counter(r["nearest_case"])
        emit(f"| {r['name']} | {len(c)} | {sum(n for _, n in c.most_common(3)) / len(r['nearest_case']):.0%} | "
             + ", ".join(f"{k} ({n})" for k, n in c.most_common(3)) + " |")
    emit("")
    emit("Reading: if most rulings share one nearest summary, the match reflects text type and boilerplate "
         "(court header vs. prose summary), not legal content, and per-case matches should not be trusted.")

    # pick the Inkling variant with the best translation retrieval as the one to report per case
    ink = [r for r in results if r["name"].startswith("inkling")]
    best = max(ink, key=lambda r: (r["de2fr"] + r["fr2de"]) / 2)
    bge = next(r for r in results if r["name"] == "bge-m3 (centred)")
    emit("")
    emit(f"## 2. Nearest Suva summary per test ruling: {best['name']} (best translation retrieval) vs bge-m3 (centred)")
    emit("")
    agree = float((best["nearest_case"] == bge["nearest_case"]).mean())
    emit(f"Best-match cosine, {best['name']}: median {best['best_cos_median']:.3f} (IQR {best['best_cos_iqr'][0]:.3f}–{best['best_cos_iqr'][1]:.3f}); "
         f"bge-m3: median {bge['best_cos_median']:.3f}. Same nearest summary case in both models: {agree:.0%}.")
    out = pd.DataFrame({
        "case_number": t.case_number.values, "language": t.language.values, "area": t.area.values, "outcome": t.outcome.values,
        "inkling_variant": best["name"], "inkling_nearest": best["nearest_case"], "inkling_nearest_lang": best["nearest_lang"],
        "inkling_best_cos": np.round(best["best_cos"], 4), "inkling_top3": best["top3"],
        "inkling_nearest_via_DE": best["nearest_case_de"], "inkling_nearest_via_FR": best["nearest_case_fr"],
        "bge_nearest": bge["nearest_case"], "bge_best_cos": np.round(bge["best_cos"], 4), "bge_top3": bge["top3"],
    }).sort_values("inkling_best_cos", ascending=False)
    path = os.path.join(DIR, "test_vs_summaries.csv")
    out.to_csv(path, index=False)
    for title, part in (("Strongest 10 matches", out.head(10)), ("Weakest 10 matches", out.tail(10))):
        emit("")
        emit(f"### {title} (Inkling)")
        emit("")
        emit("| ruling | lang | area | Inkling top-3 summaries (cos) | bge-m3 nearest (cos) |")
        emit("|---|---|---|---|---|")
        for r in part.itertuples():
            emit(f"| {r.case_number} | {r.language} | {r.area} | {r.inkling_top3} | {r.bge_nearest} ({r.bge_best_cos:.3f}) |")
    emit("")
    emit(f"Full table (all 98): `{os.path.relpath(path, N.OUT)}`")
    with open(REPORT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"→ {REPORT}")


if __name__ == "__main__":
    main()
