# Relevance learning: why Suva picks a ruling, and what predicts it

These are the findings behind the [relevance pack](../relevance_pack/README.md): what we tried, what worked, what didn't, and why. Every number comes from the scripts and reports named in each file. "Time-honest" means fitted on one labelled quarter and tested on the other.

| # | file | question |
|---|---|---|
| 1 | [01_problem_data_metrics.md](01_problem_data_metrics.md) | What is labelled, how is it scored (F2, AUC), what is a fair test? |
| 2 | [02_gate_and_rules.md](02_gate_and_rules.md) | Which rulings can be relevant at all? (the rule gate) |
| 3 | [03_prompting_apertus.md](03_prompting_apertus.md) | Can Apertus judge relevance from a prompt? (score, yes/no, IV filter, logprobs) |
| 4 | [04_nearest_neighbours.md](04_nearest_neighbours.md) | Does a ruling resemble what Suva picked before? (bge-m3, Inkling, passages, cards) |
| 5 | [05_grounded_judge.md](05_grounded_judge.md) | Does comparing with Suva's own picks and summaries help? |
| 6 | [06_knowledge_cards_and_operators.md](06_knowledge_cards_and_operators.md) | Can structured knowledge about each ruling capture Suva's reasons? |
| 7 | [07_final_flow_and_q2_result.md](07_final_flow_and_q2_result.md) | The combined flow and its Q2/2026 result |
| 8 | [08_lessons_and_next_steps.md](08_lessons_and_next_steps.md) | What we learned, and what to do next |

**Supporting material**
- `evidence/` has small scripts that reproduce numbers quoted in these notes:
  - `classify_versions.py`: the prompt-version table (§03)
  - `within_area_signals.py`: what separates picks inside UV and IV, including Suva-as-party 64% vs. 58% (§02)
  - `cards_effect_q2.py`: what the cards change in the Q2 ranking (§07)
- `pages/` has the two explainer pages shared with the team: `inkling-experiment.html` (the Inkling-2-Mini and passage-matching experiment, before/after) and `near98.html` (how close the 98 Q2 rulings sit to Suva's 55 summaries). Each is a single HTML file you can open locally; fonts load from Google Fonts.

## The story in one page

**Task.** About 2,000 rulings come out each quarter. Suva's legal team picks about 30 for its collection. We have their picks for Q4/2025 and Q1/2026 (59 rulings), plus 55 example summaries. The goal is to predict the Q2/2026 picks: high recall (F2) and a good top 30.

**1. A rule gate does most of the work.** Social-insurance chambers, accident/military (UV/MV) or disability (IV) cases, decided on the merits. That keeps 220 of 3,935 rulings in the labelled window and keeps **all 59 picks**. Inside the gate:
- UV/MV rulings are picked **61%** of the time.
- IV rulings are picked **11%** of the time.

For Q2/2026 the gate leaves 98 of 2,096 rulings.

**2. The hard part is inside the gate.** Which accident rulings are skipped? Which disability rulings are picked? Topic, metadata and Suva-as-a-party all fail to separate them. "Suva as a party" looked strong overall (64% vs. 18%), but that's the area effect in disguise. Within UV it's 64% vs. 58%.

**3. Zero-shot prompts don't solve it.** Five prompt versions (score 0–100, yes/no v1, v2, p2, p3) only move along the recall/precision trade-off:
- v1 said yes to 202 of 220 rulings.
- The stricter versions lost recall.

An IV-only filter and a logprob score didn't separate picks on held-out data either.

**4. Similarity to past picks doesn't predict picks.** We tried bge-m3, Inkling-2-Mini, passage-level matching with hub correction, and card-level matching. Matching works as *evidence*: it finds the right comparable ruling. As a *score* it's weak or harmful. Suva collects rulings that add something new, and a ruling very close to an earlier pick is often just a repeat.

**5. What works is describing *how the court reasoned*.**
- **Legal-point card:** a structured note per ruling. Two of its fields separate picks within UV, *court refines/interprets a rule* (78% picked vs. 29% when it only applies law to facts) and *full legal review* (74% vs. 52%). Within-UV AUC goes from 0.50 to about **0.72, in both directions**, the first signal that held up both ways.
- **Grounded judge:** compares the ruling with its closest Suva picks and their summaries. It adds a little on top (0.73–0.75).

**6. Final flow:**

| part | role |
|---|---|
| rule gate ∪ score | the list |
| rules + cards + judge | the score that orders it |
| card + judge reason + closest Suva pick | the explanation |

On Q2/2026 it flags **62 of 98** rulings and ranks them all.

**7. The main limit is data.** With 59 picks (16 of them IV) in two quarters, no learned list beats the fixed rule in both directions, and IV stays guesswork. More labelled quarters would help more than any further prompt tuning.
