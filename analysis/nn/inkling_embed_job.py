# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "torch",
#   "torchvision",
#   "transformers>=5.24.1",
#   "accelerate",
#   "huggingface_hub>=2.5.0",
#   "numpy",
# ]
# ///
"""HF Jobs script: embed the Suva inputs with thinkingmachines/Inkling-2-Mini (hidden-state pooling).

Reads  datasets/abby3017/suva-inkling-embed-inputs/inputs.jsonl
Writes datasets/abby3017/suva-inkling-embed-inputs/embeddings/inkling-2-mini/{embeddings.npz, meta.json}

Per text, one forward pass over  <text> + <short instruction in the text's language>  with output_hidden_states=True:
  mean_last   masked mean of the last hidden layer over the text tokens (instruction excluded)
  mean_mid    masked mean of the middle hidden layer over the text tokens
  eol_last    hidden state of the final token after the instruction ("PromptEOL": the model's summary of the text)
All vectors are L2-normalised and stored in float32.

Launch (smoke, 3 texts):  hf jobs uv run --flavor rtx-pro-6000 --secrets-file - --timeout 45m inkling_embed_job.py --limit 3
Launch (full):            hf jobs uv run --flavor rtx-pro-6000 --secrets-file - --timeout 90m inkling_embed_job.py
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import torch
from huggingface_hub import HfApi, hf_hub_download

REPO_ID = "abby3017/suva-inkling-embed-inputs"
MODEL_ID = "thinkingmachines/Inkling-2-Mini"
OUT_PREFIX = "embeddings/inkling-2-mini"
INSTRUCTION = {
    "de": "\n\nDas rechtliche Kernthema dieses Textes in einem Wort:",
    "fr": "\n\nLe thème juridique central de ce texte en un mot :",
    "it": "\n\nIl tema giuridico centrale di questo testo in una parola:",
}


def log(*a):
    print(*a, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="smoke test: only the first N rows (mixed test/summary), no upload")
    ap.add_argument("--inputs", default="inputs.jsonl", help="input file in the dataset repo (inputs.jsonl | passages.jsonl)")
    ap.add_argument("--prefix", default=OUT_PREFIX, help="folder in the dataset repo for the outputs")
    args = ap.parse_args()

    log("torch", torch.__version__, "| cuda", torch.cuda.is_available(),
        torch.cuda.get_device_name(0) if torch.cuda.is_available() else "-")
    import transformers
    from transformers import AutoModelForMultimodalLM, AutoTokenizer
    log("transformers", transformers.__version__)

    path = hf_hub_download(REPO_ID, args.inputs, repo_type="dataset")
    rows = [json.loads(line) for line in open(path, encoding="utf-8")]
    if args.limit:
        kinds = sorted({r["kind"] for r in rows})
        picked = []
        for k in kinds:  # a few rows of every kind
            picked += [r for r in rows if r["kind"] == k][: max(1, args.limit // len(kinds))]
        rows = picked[: args.limit]
    log(f"{len(rows)} texts")

    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(MODEL_ID)  # text only: the image processor is not needed
    model = AutoModelForMultimodalLM.from_pretrained(MODEL_ID, device_map="auto")
    model.eval()
    log(f"model loaded in {time.time() - t0:.0f}s | dtype {next(model.parameters()).dtype} | "
        f"GPU mem {torch.cuda.memory_allocated() / 1e9:.1f} GB")

    out = {"mean_last": [], "mean_mid": [], "eol_last": []}
    meta = {"model": MODEL_ID, "ids": [], "n_tokens": [], "n_hidden_states": None, "mid_index": None,
            "instruction": INSTRUCTION, "transformers": transformers.__version__}
    t1 = time.time()
    for i, r in enumerate(rows):
        lang = r["language"] if r["language"] in INSTRUCTION else "de"
        text_ids = tok(r["text"], add_special_tokens=True, return_tensors="pt").input_ids
        instr_ids = tok(INSTRUCTION[lang], add_special_tokens=False, return_tensors="pt").input_ids
        ids = torch.cat([text_ids, instr_ids], dim=1).to(model.device)
        n_text = text_ids.shape[1]
        with torch.no_grad():
            o = model(input_ids=ids, attention_mask=torch.ones_like(ids), output_hidden_states=True, use_cache=False)
        hs = o.hidden_states
        if meta["n_hidden_states"] is None:
            meta["n_hidden_states"] = len(hs)
            meta["mid_index"] = len(hs) // 2
            log(f"hidden_states: {len(hs)} tensors of shape {tuple(hs[-1].shape)}; mid index {meta['mid_index']}")
        last, mid = hs[-1][0].float(), hs[meta["mid_index"]][0].float()
        vecs = {"mean_last": last[:n_text].mean(0), "mean_mid": mid[:n_text].mean(0), "eol_last": last[-1]}
        for k, v in vecs.items():
            v = v / v.norm()
            if not torch.isfinite(v).all():
                raise RuntimeError(f"non-finite embedding for {r['id']} ({k})")
            out[k].append(v.cpu().numpy())
        meta["ids"].append(r["id"])
        meta["n_tokens"].append(int(ids.shape[1]))
        if i < 3 or (i + 1) % 25 == 0:
            log(f"{i + 1}/{len(rows)} {r['id']} tokens {ids.shape[1]} | {time.time() - t1:.0f}s | "
                f"peak GPU {torch.cuda.max_memory_allocated() / 1e9:.1f} GB")

    arrays = {k: np.stack(v).astype(np.float32) for k, v in out.items()}
    for k, a in arrays.items():
        log(f"{k}: shape {a.shape}, norms {np.linalg.norm(a, axis=1).min():.4f}–{np.linalg.norm(a, axis=1).max():.4f}")
    meta["seconds_embedding"] = round(time.time() - t1, 1)
    meta["peak_gpu_gb"] = round(torch.cuda.max_memory_allocated() / 1e9, 1)

    if args.limit:
        log("smoke test done; nothing uploaded")
        return
    np.savez_compressed("/tmp/embeddings.npz", **arrays)
    with open("/tmp/meta.json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    api = HfApi()
    if not api.repo_info(REPO_ID, repo_type="dataset").private:
        sys.exit("dataset is not private; refusing to upload")
    for f in ("embeddings.npz", "meta.json"):
        api.upload_file(path_or_fileobj=f"/tmp/{f}", path_in_repo=f"{args.prefix}/{f}", repo_id=REPO_ID,
                        repo_type="dataset", commit_message=f"Inkling-2-Mini embeddings: {f}")
    log(f"uploaded to datasets/{REPO_ID}/{args.prefix}/")


if __name__ == "__main__":
    main()
