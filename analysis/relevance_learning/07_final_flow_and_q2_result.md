# 7. Final flow and the Q2/2026 result

Code: [`analysis/relevance_pack/`](../relevance_pack/README.md). Full report: `analysis/relevance_pack/output/report.md`.

## Flow

| step | what | role |
|---|---|---|
| gate | 8C/9C · UV/MV or IV · not procedural | which rulings can be relevant |
| 1 card | Apertus: court_action, standard of review, legal question, rule stated … | **score** (how the court reasoned) + explanation |
| 2 matching | bge-m3 passages + CSLS → the 2 closest Suva picks | **evidence** for the judge |
| 3 judge | Apertus: ruling vs those picks + Suva summaries → verdict + reason | **score** (small) + explanation |
| 4 score | logistic regression on rules + card fields + judge verdict | the **order**; the list = rule flag ∪ score ≥ cut-off |

## How the combinations compare (time-honest, both directions)

| version | AUC within UV: Q4→Q1 | AUC within UV: Q1→Q4 | top 30: Q4→Q1 | top 30: Q1→Q4 |
|---|---:|---:|---:|---:|
| rules only | 0.50 | 0.50 | 17 / 31 | 20 / 28 |
| rules + judge | 0.61 | 0.57 | 15 | 20 |
| rules + cards | 0.71 | 0.72 | 20 | 20 |
| **rules + cards + judge** (final) | **0.73** | **0.75** | 19 | 20 |
| rules + cards + judge + card NN | 0.70 | – | 17 | – |
| rules + cards + judge + card NN + passage NN | 0.68 | – | 16 | – |

On Q4, top 30 can't separate the versions: Q4 has only 26 UV rulings, so any score that ranks UV first finds 20 of 28.

**F2 of the list:**

| list | Q4 → Q1 | Q1 → Q4 |
|---|---:|---:|
| fixed rule | 0.771 | 0.695 |
| learned list (rules + cards + judge) | 0.663 | 0.755 |

Neither list wins in both directions, so the final list is the **union** (rule ∪ score ≥ cut-off). It's the recall-safe choice under F2.

## Final model (fitted on all 220 rulings, 59 picks)

| feature | weight (standardised) |
|---|---:|
| is_uv | +1.21 |
| judge: applied | −0.51 |
| iv_not_dismissed | +0.34 |
| card: court refines/interprets a rule | +0.33 |
| card: full legal review | +0.32 |
| judge: different_issue | −0.22 |
| judge: own_legal_point | −0.15 |
| judge: new_aspect | +0.08 |

The cut-off is the median over 20 repeated 5-fold CVs (cross-validated F2 of the union list on the 220: about 0.75).

## Q2/2026 (98 gated rulings)

| | UV/MV | IV | total |
|---|---:|---:|---:|
| flagged relevant | 30 / 30 | 32 / 68 | **62 / 98** |

- **The list:** the rule flags 59, and the score adds 3 more IV rulings.
- **Judge verdicts:** 82 applied, 9 new aspect, 5 departure, 1 different issue, 1 unparsed.
- **No leakage:** none of the 98 is among Suva's 82 earlier picks, and no ruling was matched to itself.

**Top of the list (cards and judge agree):**

| ruling | judge | legal question |
|---|---|---|
| 8C_419/2025 | new aspect | ending care benefits and daily allowance once the condition is stable |
| 8C_137/2025 | departure | overlap of a disability pension with a supplementary accident pension |
| 8C_184/2026 | new aspect | stopping benefits retroactively after a misstep with an operated tendon rupture |

They're followed by rulings where the court refines a rule under full review: table-wage deduction (Art. 16 ATSG), the accident definition (Art. 4 ATSG), pre-injury income when the person had already been given notice, and insured earnings for a pension starting more than 5 years after the accident.

**What the cards change in Q2:**
- Without them, 19 of 30 UV rulings tie at the same score (the judge says *applied*). With them there are 16 distinct scores.
- 6 of the top 30 change: 6 UV rulings where the court only applies law or confirms under arbitrariness review move down, and 6 IV rulings where the court refines a rule move up.

**Expected quality (ballpark, from Q4/Q1):**
- recall of the list about 0.90–0.94
- F2 about 0.70–0.77
- about 19–20 real picks in the top 30

The weak spot is IV: 32 IV rulings are flagged, and only a few will be picks.

**Output:** `analysis/relevance_pack/output/q2_2026_relevance.csv`, one row per ruling: rank, score, flags, verdict, court action, review, why higher, closest Suva pick, legal question, rule stated, judge reason.
