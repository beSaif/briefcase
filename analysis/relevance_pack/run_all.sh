#!/usr/bin/env bash
# Full relevance flow: cards → passage matching → grounded judge → score, for the labelled train rulings and Q2/2026.
# About 2 × 318 Apertus calls (~20 min via Keera) plus local bge-m3 embeddings. Run from the repo root.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
LLM_DEPS=(--with langfuse==5.2.0 --with openai==3.60.0 --with pandas)
EMB_DEPS=(--with sentence-transformers==6.3.0 --with pandas)
for split in train test; do
  uv run --no-project "${LLM_DEPS[@]}" python analysis/relevance_pack/step1_cards.py --split "$split"
  HF_HUB_OFFLINE=1 uv run --no-project "${EMB_DEPS[@]}" python analysis/relevance_pack/step2_match.py --split "$split"
  uv run --no-project "${LLM_DEPS[@]}" python analysis/relevance_pack/step3_judge.py --split "$split"
done
uv run --no-project --with pandas --with scikit-learn python -W ignore analysis/relevance_pack/step4_score.py
