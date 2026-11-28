# Relevance pack

The full flow that finds the Federal Supreme Court rulings relevant to Suva, gives each one a relevance score, and explains it. Everything runs on Apertus 70B (Keera gateway) plus a local bge-m3 embedding model, traced in Langfuse.

How we got here, and what else was tried: [`../relevance_learning/`](../relevance_learning/README.md).

## Flow

```
~2,000 rulings per quarter
   │  rule gate (H2): chambers 8C/9C · accident/military (UV/MV) or disability (IV) · not procedural
   ▼
gated rulings (Q4/25 + Q1/26: 220, of which 59 Suva picks · Q2/26: 98)
   │
   ├─ step 1  legal-point card (Apertus): what the court decided and HOW
   │          court_action · standard of review · legal question · rule stated · provisions · outcome
   │
   ├─ step 2  passage matching (bge-m3, CSLS): the 2 Suva picks whose reasoning is closest
   │          → evidence for the judge, not a score feature
   │
   ├─ step 3  grounded judge (Apertus): new ruling vs those picks + Suva's own summaries
   │          verdict new_aspect | departure | applied | different_issue · own legal point · reason
   │
   └─ step 4  score = logistic regression on rules + card fields + judge verdict
              list   = rule flag ∪ score ≥ cut-off        (Suva's F2: recall counts 4×)
              order  = score                              (top-30 hit score)
              reason = card legal question + judge reason + closest Suva pick
```

## Files

| file | what it does |
|---|---|
| `config.py` | paths, model names, Langfuse prompt/experiment names, text limits |
| `data.py` | H2 gate, the 220 labelled rulings, the 98 Q2 rulings, Suva's picks and summaries, the court's dispute statement |
| `passages.py` | split considerations into passages; interpretation markers; articles normalised to German law names; boilerplate flag |
| `llm.py` | `.env` loading (values never printed), Langfuse + async Keera client, prompt push (new version only on change), JSON parsing |
| `prompts_card.py` | card prompt v1, DE + FR (Langfuse `suva-kb-card-de/-fr`) |
| `prompts_judge.py` | grounded judge prompt v1, DE + FR (Langfuse `suva-triage-judge-de/-fr`) |
| `step1_cards.py` | one card per ruling → `output/cards_<split>.jsonl` |
| `step2_match.py` | passage matching to Suva's picks (time-honest anchors) → `output/evidence_<split>.json` |
| `step3_judge.py` | judge vs the 2 closest picks → `output/judge_<split>.jsonl` |
| `step4_score.py` | time-honest check both ways, final fit on all 220, Q2 table → `output/q2_2026_relevance.csv`, `output/report.md` |
| `metrics.py` | F2, AUC, F2-optimal cut-off |
| `run_all.sh` | the whole flow for train and test |

Prompts are asked in the ruling's language: French rulings get the French prompt, German and Italian ones the German prompt. Answer keys and enum values are English, so one parser and one feature table serve all languages.

## Run

From the repo root. `.env` must hold `LANGFUSE_BASE_URL`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `KEERA_ENDPOINT`, `CSCS_API_KEY`. bge-m3 must be in the local Hugging Face cache.

```bash
analysis/relevance_pack/run_all.sh          # everything (~2 × 318 Apertus calls, ~20 min)
# or one step, e.g. only re-score from existing outputs (no API calls):
uv run --no-project --with pandas --with scikit-learn python -W ignore analysis/relevance_pack/step4_score.py
```

Steps 1 and 3 take `--split train|test` and `--limit N` for a smoke run. Each run appears as a Langfuse experiment (`suva-kb-cards`, `suva-triage-judge`), with one trace per ruling.

## Result (see `output/report.md`)

**Time-honest check:** fit on one labelled quarter, test on the other.

| | Q4/25 → Q1/26 | Q1/26 → Q4/25 |
|---|---:|---:|
| AUC within UV: rules only | 0.50 | 0.50 |
| AUC within UV: rules + cards + judge | **0.73** | **0.75** |
| F2: fixed rule | 0.771 | 0.695 |
| F2: rules + cards + judge (learned cut-off) | 0.663 | 0.755 |

**Q2/2026:** 62 of 98 rulings flagged relevant: all 30 UV/MV and 32 of 68 IV. That is the rule's 59 plus 3 added by the score. All 98 come with score, rank and reasoning.

**Reproducibility:** this pack reproduces the experiment results it was extracted from:
- identical prompts (Langfuse reports "unchanged")
- identical top-2 matched picks for 220 of 220 train rulings
- identical scores for the 98

The cut-off is the median over 20 repeated 5-fold CVs, because a single CV run's cut-off ranged from 0.19 to 0.99 across seeds.

## Limits

- **Small data:** 59 picks (43 UV, 16 IV) in two quarters. IV is barely testable, with 5 and 8 IV picks per quarter.
- **The judge is strict:** it calls about 85% of rulings "applied". The card fields do most of the ordering inside UV.
- **The list needs more data to beat the rule:** neither the fixed rule nor the learned list wins in both directions. The union of the two is the recall-safe choice for F2.
