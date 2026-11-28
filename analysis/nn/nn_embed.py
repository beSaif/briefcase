"""Embed train, Q3-summary, test cases and Suva's summaries with BAAI/bge-m3 (multilingual DE/FR/IT, one shared space).

Runs locally (cached Hugging Face weights, no network: HF_HUB_OFFLINE=1). Writes analysis/output/nn/embeddings.npz:
  issue_<key>    one vector per case: the court's statement of the dispute
  chunks_<key>   one vector per case: mean of its overlapping consideration chunks (whole ruling, nothing truncated)
  summary        one vector per summary text (German and French separately)
plus embeddings_index.json with the row order and metadata.
Run: uv run --no-project --with sentence-transformers==6.3.0 --with pandas python analysis/nn/nn_embed.py
"""
import json
import os
import time

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np  # noqa: E402
from sentence_transformers import SentenceTransformer  # noqa: E402

import nn_common as N  # noqa: E402

MODEL = "BAAI/bge-m3"


def main():
    import torch
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model = SentenceTransformer(MODEL, device=device)
    model.max_seq_length = 1536  # chunks are ~3,000 chars ≈ 700–1,000 tokens; issue texts are shorter

    def enc(texts):
        return model.encode(texts, batch_size=8, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)

    sets = {"train": N.train_cases(), "q3": N.q3_summary_positives(), "test": N.test_cases()}
    arrays, index = {}, {}
    t0 = time.time()
    for key, df in sets.items():
        issues, found, all_chunks, owner, meta = [], [], [], [], []
        for i, r in enumerate(df.itertuples()):
            d = N.load_decision(r.split, r.json_file)
            txt, ok = N.issue_text(d)
            issues.append(txt)
            found.append(ok)
            cs = N.chunks(d)
            all_chunks += cs
            owner += [i] * len(cs)
            meta.append({"case_number": d["case_number"], "language": d.get("language"),
                         "decision_date": d["index"].get("decision_date"), "json_file": r.json_file})
        arrays[f"issue_{key}"] = enc(issues)
        ce = enc(all_chunks)
        owner = np.array(owner)
        pooled = np.stack([ce[owner == i].mean(axis=0) for i in range(len(df))])
        arrays[f"chunks_{key}"] = pooled / np.linalg.norm(pooled, axis=1, keepdims=True)
        index[key] = {"rows": meta, "issue_marker_found": found, "n_chunks": int(len(all_chunks))}
        print(f"{key}: {len(df)} cases, {len(all_chunks)} chunks, {time.time() - t0:.0f}s", flush=True)

    summ = N.summary_anchors()
    arrays["summary"] = enc([s["text"] for s in summ])
    index["summary"] = {"rows": [{"case_number": s["case_number"], "lang": s["lang"]} for s in summ]}
    print(f"summaries: {len(summ)} texts, {time.time() - t0:.0f}s")

    np.savez_compressed(os.path.join(N.NN_OUT, "embeddings.npz"), **arrays)
    with open(os.path.join(N.NN_OUT, "embeddings_index.json"), "w", encoding="utf-8") as fh:
        json.dump({"model": MODEL, "device": device, **index}, fh, ensure_ascii=False, indent=1)
    print(f"→ {N.NN_OUT}/embeddings.npz ({device})")


if __name__ == "__main__":
    main()
