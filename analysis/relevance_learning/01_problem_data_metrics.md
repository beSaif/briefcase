# 1. Problem, data and metrics

## Labels
- **Suva's xlsx:** 59 picked rulings in Q4/2025 and Q1/2026. Each xlsx quarter is the **decision-date** quarter, which holds for 59 of 59. So the fully labelled window is decisions dated 2025-10-01 to 2026-03-31.
- **Example summaries:** 55 rulings that Suva summarised, in German and French (`judgements/Export_*.html`). 23 of them are Q3/2025 picks outside the xlsx window. They count as positives, but Q3 has no negatives (unlabelled ≠ not picked).
- **Q2/2026 (the test):** 2,096 rulings decided April–June 2026, with no labels.

| set | rulings | after the gate | Suva picks |
|---|---:|---:|---:|
| labelled window (Q4/25 + Q1/26) | 3,935 | 220 (Q4: 96, Q1: 124) | 59 (Q4: 28, Q1: 31) |
| Q2/2026 | 2,096 | 98 | ? |

## Metrics
- **F2:** Suva's scoring of the list. It combines precision and recall with recall weighted 4×, so a missed relevant ruling costs more than an unnecessary one.
- **What one ruling is worth under F2:** a flagged pick adds 5 to the numerator and 1 to the denominator, and a flagged non-pick adds 1 to the denominator. So a group of rulings is worth flagging when its pick rate is above F2/5, **about 15%** at F2 ≈ 0.75. UV/MV rulings (61%) should always be flagged. IV rulings (11%) only when something lifts them above about 15%.
- **AUC:** how well a score *orders* picks above non-picks. 0.5 is a coin flip, 1.0 is perfect.
  - **Overall AUC** mostly rewards separating UV from IV, which the rule already does.
  - **AUC within UV** and **AUC within IV** measure the real judgment call. They're the main numbers in these notes.
- **Picks in top 30:** the hackathon's hit score for the ordering.

## What counts as a fair test
- **Time-honest:** fit or tune on one quarter, test on the other: Q4→Q1, and where possible also Q1→Q4. A result that holds in only one direction is treated as noise. With 5–8 IV picks per quarter, one or two rulings swing an IV AUC by 0.2.
- **No leakage:** anything mined or chosen (prompt examples, mined questions, cut-offs) uses the fitting quarter only. Example cases used in a prompt are left out when that prompt is evaluated.
- **The cut-off for a learned list** is chosen on the fitting data by cross-validation. In the final pack it's the median over 20 repeated CVs, because a single CV run's cut-off ranged from 0.19 to 0.99 across seeds.

Sources: `analysis/labels.py`, `analysis/output/theory.md`, `analysis/llm_probe/probe_common.py`.
