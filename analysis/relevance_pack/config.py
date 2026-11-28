"""Relevance pack: paths, models and Langfuse names in one place.

Inputs (built earlier in the repo, not by this pack):
  data/<split>/decisions/*.json                       parsed rulings (train, q2-2026-decided)
  analysis/output/features.csv, labels.csv            Phase A features + Suva labels (xlsx + example summaries)
  analysis/relevant/q2-2026-decided/funnel.csv        H2-gated Q2/2026 rulings (the 98)
  judgements/Export_*.html                            Suva's example summaries (DE + FR)
  .env                                                LANGFUSE_* and KEERA_ENDPOINT / CSCS_API_KEY (never printed)
Outputs: analysis/relevance_pack/output/
"""
import os
import sys

PACK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(PACK))  # analysis/ → common.py

from common import DATA, JUDG, OUT, RELEVANT, ROOT  # noqa: E402,F401

OUTPUT = os.path.join(PACK, "output")
os.makedirs(OUTPUT, exist_ok=True)

TRAIN_SPLIT, TEST_SPLIT = "train", "q2-2026-decided"
FIT_QUARTERS = ("2025 Q4", "2026 Q1")          # the fully labelled window

LLM = "apertus-v1-5-70b"                        # via the Keera gateway (OpenAI-compatible)
EMBEDDER = "BAAI/bge-m3"                        # local, offline (HF_HUB_OFFLINE=1)
CONCURRENCY = 8

PROMPT_LABEL = "latest"
CARD_PROMPTS = {"de": "suva-kb-card-de", "fr": "suva-kb-card-fr"}
JUDGE_PROMPTS = {"de": "suva-triage-judge-de", "fr": "suva-triage-judge-fr"}
EXPERIMENTS = {"cards": "suva-kb-cards", "judge": "suva-triage-judge"}

# Ruling text sent to the card prompt (characters)
HEAD_CHARS, FACTS_CHARS, DISP_CHARS = 2500, 3000, 1500
CONS_HEAD, CONS_TAIL = 12000, 8000

# Passage matching and judge inputs
CSLS_K = 5
SUBSTANTIVE_LAWS = ("UVG", "UVV", "ATSG", "ATSV", "IVG", "IVV", "MVG", "VVG", "AHVG")
JUDGE_REFS, PARA_CHARS, SUMMARY_CHARS = 2, 1500, 1500
