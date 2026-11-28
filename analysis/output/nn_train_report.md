# Relevance score on the training data: fitted on 2025 Q4, tested on 2026 Q1

Q4: 96 gated rulings, 28 Suva picks. Q1: 124 gated rulings, 31 picks. Judge parsed for 217 of 220.

## 1. The judge on its own: how often did Suva pick a ruling, per answer?

| judge answer | Q4 picked / n | Q1 picked / n |
|---|---|---|
| own legal point = yes | 11 / 27 (41%) | 13 / 43 (30%) |
| verdict = new_aspect | 6 / 11 (55%) | 7 / 17 (41%) |
| verdict = departure | 1 / 1 (100%) | 1 / 2 (50%) |
| verdict = applied | 21 / 84 (25%) | 22 / 102 (22%) |
| verdict = different_issue | 0 / 0 (0%) | 0 / 1 (0%) |
| everything (base rate) | 28 / 96 (29%) | 31 / 124 (25%) |

## 2. Score versions on Q1 (never seen while fitting)

Rules baseline (UV on the merits + IV not dismissed, a fixed rule): F2 **0.771** (precision 0.45, recall 0.94, 64 flagged).

| version | AUC | AUC within UV | AUC within IV | F2 at Q4 cut-off | precision | recall | flagged | picks in top 30 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rules only | 0.703 | 0.500 | 0.222 | 0.685 | 0.52 | 0.74 | 44 | 17 of 31 |
| rules + matching | 0.713 | 0.516 | 0.262 | 0.673 | 0.49 | 0.74 | 47 | 17 of 31 |
| rules + judge | 0.782 | 0.614 | 0.526 | 0.691 | 0.44 | 0.81 | 57 | 15 of 31 |
| all | 0.792 | 0.648 | 0.547 | 0.683 | 0.42 | 0.81 | 59 | 17 of 31 |

## 3. What the full score relies on (standardised weights, fitted on Q4)

| feature | weight |
|---|---:|
| is_uv | +1.32 |
| v_applied | -0.35 |
| v_new_aspect | +0.31 |
| pair_shares_article | +0.23 |
| interp_in_pair | -0.20 |
| v_departure | +0.17 |
| shares_article | -0.12 |
| iv_not_dismissed | -0.11 |
| own_legal_point | -0.10 |
| mutual | +0.10 |
| csls | -0.06 |
| v_different_issue | +0.00 |

Q1 scores per ruling: `nn_train/scores_q1.csv`
