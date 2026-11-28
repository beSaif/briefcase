# 5. Grounded judge: compare the ruling with Suva's own picks

Zero-shot prompts ask "is this relevant?" with nothing to compare against. The judge gives Apertus a reference point instead: for each ruling, its **2 best-matching Suva picks** (from passage matching, 04), each with
- **Suva's own summary** of the pick, which shows what Suva found important
- **the pick's matching paragraph** and **the new ruling's matching paragraph**
- **the substantive articles** both cite

The judge answers two concrete questions:
1. **own_legal_point:** does the new ruling state or refine a rule that applies beyond this case? (yes | no)
2. **verdict** against the references:
   - `new_aspect`: same legal question, a new point added
   - `departure`: decides differently, or changes practice
   - `applied`: the same rule, applied to one case
   - `different_issue`: the similarity is superficial

It also returns a short reason. Anchors are time-honest: picks decided before 2026, and a Q4 ruling never sees itself. The prompt is in DE/FR (`suva-triage-judge-de/-fr`).

## Result on the 220 labelled rulings (parse rate 98.6%)

| judge says | Q4: share picked | Q1: share picked |
|---|---:|---:|
| new_aspect | **55%** (6/11) | **41%** (7/17) |
| applied | 25% (21/84) | 22% (22/102) |
| everything (base rate) | 29% | 25% |

**The verdict carries real signal in both quarters:** *new aspect* is picked about twice as often as *applied*. But the judge is strict. It calls about 85% of rulings *applied*, so it misses many picks.

## As a score feature

| | Q4 → Q1: AUC within UV | Q1 → Q4: AUC within UV |
|---|---:|---:|
| rules only | 0.50 | 0.50 |
| rules + judge | 0.61 | 0.57 |

**A real gain, but smaller and less stable than the cards** (06). On top of the cards it adds a little: 0.71 → 0.73 and 0.72 → 0.75.

## What it's best at: the explanation
For each ruling the judge says, in the ruling's language, which earlier Suva pick it compares to and why it's new, a departure, or only an application. For example, "Like 8C_719/2024, which Suva picked; this ruling adds …". That's the "Begründung der Relevanz" a lawyer needs.

## Improvement ideas (not done)
- Loosen *applied* (it's too dominant), using the Q4 picks it called *applied* to write the next version. Tune on Q4, test on Q1.
- Give 3 references instead of 2.
- Write a separate IV version that asks "does this carry over to accident insurance?".

Sources: `analysis/llm_probe/judge_prompts.py`, `analysis/nn/judge_prepare.py`, `analysis/nn/train_score.py`, `analysis/output/nn_train_report.md`, and the Langfuse experiment `suva-triage-judge`.
