# Brief for diagrams: how Suva selects Federal Supreme Court rulings, and how well Apertus 70B reproduces it

Please create clear, presentation-ready diagrams (one per section below) from these numbers. Audience: Suva's legal experts and hackathon judges, no ML background. Use plain labels; German legal terms may stay in brackets. All numbers are final, do not invent others.

## Context
Suva (Switzerland's largest accident insurer) reads the new Federal Supreme Court rulings each quarter and selects the ones relevant for handling accident claims. We have Suva's selections for decisions dated Oct 2025 – Mar 2026: 59 selected rulings out of 3,935. Goal: reproduce the selection automatically. Scoring in the challenge is F2, which counts recall 4× as much as precision ("missing a relevant ruling is worse than flagging an extra one").

## Diagram 1: the selection funnel (decisions dated Oct 2025 – Mar 2026)
| Stage | Rulings kept | Suva picks among them | Share picked |
|---|---:|---:|---:|
| All rulings | 3,935 | 59 | 1.5% |
| H1: social-insurance chambers 8C / 9C | 693 | 59 | 9% |
| + subject area accident/military insurance (UV/MV) or disability insurance (IV) | 292 | 59 | 20% |
| H2: + decided on the merits (not inadmissible, withdrawn or single-judge) | 220 | 59 | 27% |
| … of which accident/military insurance (UV/MV) | 70 | 43 | 61% |
| … of which disability insurance (IV) | 150 | 16 | 11% |
Key message: three simple rules keep all 59 picks and cut 3,935 rulings to 220. Suggested form: funnel or stepped bar, with the final split into UV (61% picked) and IV (11% picked).

## Diagram 2: what decides the pick within the 220 (the theory)
- Accident insurance (UV): relevant by default (~60%). Not picked when the court only applied settled law to one person's medical facts (causality of specific complaints, relapse, an injury-compensation percentage), usually under a limited "arbitrariness" review. Picked rulings are longer (median 17k vs 13k characters) and cite the accident-insurance law more often (7.3 vs 3.1 citations).
- Disability insurance (IV): not relevant by default (~11%). Picked only when the principle carries over to accident insurance (income comparison / wage tables, helplessness allowance, duty to mitigate damage, payment to third parties, procedure).
- Rare exceptions outside the rules: a procedural deadline trap Suva flagged as a warning to colleagues (8C_455/2025); a private-insurance ruling whose principle carries over (4A_106/2025).
Suggested form: decision tree (gate → UV / IV branch → "legal point with reach?" / "carries over to UV?").

## Diagram 3: can Apertus 70B tell picks from non-picks? (220 gated cases, 59 picks)
F2 (higher is better; 1.0 = perfect):
| Method | F2 | Precision | Recall | Predicted "relevant" |
|---|---:|---:|---:|---:|
| Rules only (UV on the merits + IV not dismissed) | 0.737 | 0.49 | 0.85 | 103 |
| Apertus 70B, 0–100 score (best cut-off ≥90) | 0.673 | 0.48 | 0.75 | – |
| Apertus 70B-thinking, 0–100 score (best cut-off ≥30) | 0.679 | 0.34 | 0.90 | – |
| Apertus 70B, yes/no classification | 0.645 | 0.28 | 0.97 | 202 |
| Saying "yes" to all 220 | 0.647 | 0.27 | 1.00 | 220 |
Key message: none of the prompt-only runs beats the simple rules; the yes/no classifier is no better than saying yes to everything. Suggested form: horizontal bar chart of F2 with the rules baseline as a highlighted reference line.

## Diagram 4: why: the model learns the area, not Suva's line
AUC = probability that a random pick is scored above a random non-pick (0.5 = coin flip, 1.0 = perfect).
| | 70B score | 70B-thinking score |
|---|---:|---:|
| AUC overall (all 220) | 0.71 | 0.72 |
| AUC within accident insurance (70 cases) | 0.57 | 0.59 |
| AUC within disability insurance (150 cases) | 0.51 | 0.56 |
Explanation: the overall AUC looks decent only because the model scores accident cases high and disability cases low, which the rules already do. Within each area it is close to a coin flip; almost every accident case gets a score of 95 (median 95 for picks and non-picks alike).
Suggested form: grouped bars with a dashed "coin flip = 0.5" line.

## Diagram 5: yes/no classification, confusion matrix (70B, 219 parsed answers)
| | Suva picked | Suva did not pick |
|---|---:|---:|
| Model said yes | 56 | 146 |
| Model said no | 2 | 15 |
Also: the model rated its confidence "high" in 205 of 220 answers, and called 200 of 220 cases a "legal question", so its self-assessment carries no information.
Suggested form: 2×2 confusion matrix heat map.

## Diagram 6: next steps
1. Prompt v2: ask what the court actually reviewed (a free legal question vs. only an arbitrariness check of the facts), with the consideration number and a quote as evidence.
2. Prompt v3: add 2–3 contrasting examples (picked vs. not picked, same topic) from Q4 2025.
3. Develop on Q4 2025 cases only, measure on Q1 2026, so we don't overfit; compare against the rules (F2 0.737).
4. Then combine rules + the model's structured answers in a small trained scorer; try yes-token probabilities as a smooth score.
Suggested form: simple left-to-right roadmap.
