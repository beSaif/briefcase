# 6. Knowledge approach: legal-point cards and mined yes/no operators

The question: instead of more prompt wording or more similarity, can we capture *knowledge*? What did the court do, and which kinds of rulings does Suva favour or skip? Can that knowledge be turned into signals a model can learn from on the 220 labelled rulings?

## 6.1 Legal-point cards (worked)
**Apertus reads each ruling once and fills a fixed card.** The keys and enum values are English. The text is in the ruling's language. The fields:

| field | content |
|---|---|
| legal_question | the question the court decided, in one sentence |
| decisive_provisions, leading_cases, legal_concepts | e.g. Art. 16 ATSG · BGE 148 V 174 · Leidensabzug |
| **court_action** | interpret · refine · extend · confirm_disputed · apply_to_facts · arbitrariness_only · depart · procedural |
| **standard_of_review** | full · arbitrariness · mixed |
| revised_law | yes / no |
| rule_stated | the general rule the court formulates, or NONE |
| outcome, winner, insurer | dismissed/upheld/…, insured/insurer/mixed, Suva/other/IV office |
| evidence_quote | a short verbatim quote |

**Parse rate:** 217 of 220 train cards and 95 of 98 test cards (`suva-kb-card-de/-fr`, experiment `suva-kb-cards`).

**Two fields separate picks within UV:**

| card says (UV rulings) | picked |
|---|---:|
| court **refines / interprets** a rule | **78%** (31/40) |
| court **confirms** a disputed rule | 53% (8/15) |
| court only **applies settled law to the facts** | 29% (2/7) |
| **full** legal review | **74%** (17/23) |
| arbitrariness review only | 52% (11/21) |

`rule_stated` didn't help: the model filled it for nearly every ruling.

**As features** (card_rule_work, card_fact_only, card_full_review, card_insured_wins):

| | Q4 → Q1 | Q1 → Q4 |
|---|---:|---:|
| AUC within UV: rules only | 0.50 | 0.50 |
| AUC within UV: **rules + cards** | **0.71** | **0.72** |
| picks in top 30: rules only | 17 of 31 | 20 of 28 |
| picks in top 30: **rules + cards** | **20** of 31 | 20 of 28 |

**This is the first signal that holds in both directions.** It captures Suva's stated logic: rulings where the court *works on the rule* are collected, rulings where it *applies settled law to one person's medical facts* are skipped.

## 6.2 Mined yes/no operators (didn't work)
- **The idea (a concept bottleneck):**
  - Show Apertus contrast sets of Q4 picked vs. not-picked cards (plus Suva's summaries for the picks).
  - Let it propose yes/no questions that explain the difference, merged with 5 seed hypotheses from the gate analysis into 20 operators (DE + FR, English IDs).
  - Answer all 20 for every ruling in one call, with P(yes) from logprobs.
  - Learn which answers predict picks.
- **What came out:** mostly **topic** questions ("is it about Art. 6 para. 2 UVG?", "is it about Soziallohn?"), even though the prompt asked for general properties. They were fitted to the 9 UV and 8 IV picks in Q4. **Only 6 of 20 were stable across quarters,** and adding them made the score worse:

| on Q1 (fitted on Q4) | AUC within UV | picks in top 30 |
|---|---:|---:|
| rules + cards | 0.71 | 20 |
| rules + cards + operators | 0.65 | 18 |
| rules + operators | 0.57 | 14 |

**Lesson: from a few dozen examples an LLM learns *what the examples were about*, not *why they were chosen*.** The knowledge that carries over is about **how the court reasons**, which is exactly what the card fields encode.

## Improvement ideas (not done)
1. **More reasoning fields on the card:**
   - "Is this the first Federal Court ruling on this question?"
   - "Does the court distinguish a named leading case?"
   - "Does it depart from cantonal practice?"
2. **Mine "why", not "what":** show the miner only the reasoning fields, never the legal question or concepts.
3. **Check court_action on about 20 rulings against the text**, since most of the signal rests on that field.

Sources: `analysis/kb/` (`card_prompts.py`, `cards.py`, `mine_criteria.py`, `run_operators.py`, `score.py`, `both_ways.py`), `analysis/output/kb_report.md`, and `analysis/output/kb/operators_v1.json` (all 20 operators with DE/FR text).
