# 3. Prompting Apertus 70B: can it judge relevance from the ruling alone?

All runs are on the 220 gated train rulings, with the prompt in the ruling's language (German for de/it, French for fr), tracked in Langfuse (experiments `suva-triage-relevance`, `suva-triage-classify`).

## 3.1 Relevance score 0–100 (v1)

| model | AUC | AUC within UV | AUC within IV | best F2 (in-sample cut-off) |
|---|---:|---:|---:|---:|
| apertus-v1-5-70b | 0.713 | 0.573 | 0.512 | 0.673 |
| apertus-v1-5-70b-thinking | 0.724 | 0.587 | 0.559 | 0.679 |

- **The overall AUC is mostly area:** inside an area the score is close to a coin flip.
- **The thinking variant adds little,** at about 3× the tokens.
- **The French prompt scored higher than the German one** (AUC 0.81 vs. 0.68). Treat that as a sample effect, not a reason to translate.

## 3.2 Yes/no classification with reasons

| version | what changed | said yes | precision | recall | F2 | F2 if all UV are flagged and the LLM decides IV only |
|---|---|---:|---:|---:|---:|---:|
| v1 | criteria + "if in doubt, include" | 202 / 220 | 0.28 | 0.95 | 0.639 | 0.649 |
| v2 | default *no*, needs a named UVG hook, stricter IV | 65 / 218 | 0.55 | 0.61 | 0.598 | 0.721 |
| v2-p2 | restructured; hard "clarifies a rule" gate | 44 | 0.52 | 0.39 | 0.411 | 0.690 |
| v2-p3 | softened gate ("in real doubt include") | 69 | 0.45 | 0.53 | 0.508 | 0.706 |

The fixed rule on the same 220 rulings scores F2 **0.737**.

**What this shows: rewording moves along the trade-off but never beats it.** v1 was lenient (yes to everything plausible), and each stricter version lost recall faster than it gained precision. Even within UV, flagging every UV ruling (F2 about 0.89 there, because 61% are picks) beats every prompt's UV decisions.

## 3.3 IV-only filter (v2-p4): area as the prior, the LLM as tie-breaker
The idea came from a review:
1. Decide by area: flag all UV.
2. Use the LLM only on IV.
3. Give it contrast pairs from Q4: picked vs. not-picked IV rulings on similar topics.

The prompt asked for a 3-level grade (`clear_no | possible | likely`).

| grade | Q4 picked | Q1 picked |
|---|---|---|
| likely | 4 / 54 (7%) | 6 / 69 (9%) |
| clear_no | 1 / 10 (10%) | 2 / 11 (18%) |

The model called 123 of 150 rulings "likely" and never used "possible". The reason: nearly every IV ruling cites ATSG Art. 16 or 17, so "rests on a rule shared with accident insurance" was almost always met. Q1 list F2: 0.685, against the rule's 0.771.

## 3.4 IV yes-probability from logprobs (v2-p4-logprob)
- **Setup:** same criteria, but a one-word answer; P(yes) is read from the token probabilities. The gateway supports `logprobs`, and all of the probability fell on yes/no tokens.
- **Results:**
  - **Within-IV AUC:** 0.72 on Q4 (example cases removed) but **0.44** on Q1, below chance.
  - **Confidence:** Apertus is over-confident (almost every answer near 0 or 1), and 4 of the 8 Q1 IV picks got P(yes) ≈ 0.
  - **Q1 list F2:** 0.657, or 0.759 when "IV not dismissed" is added back. Both are below the rule.

## Takeaways
1. **Asked in the abstract ("is this relevant to Suva?"), Apertus says yes to most rulings.** Asked to be strict, it drops picks along with non-picks. The prompt can't see what Suva sees.
2. **The F2 arithmetic matters more than the wording:** flag every UV ruling. The only room for an LLM yes/no is IV, and with 16 IV picks no IV method can be validated.
3. **A logprob score gives a ranking, but not a better one** when the underlying question is the wrong one.

Sources: `analysis/llm_probe/` (`prompts.py`, `iv_prompts.py`, `run_probe.py`, `iv_eval.py`, `iv_logprob_eval.py`), and the reports `analysis/output/llm_probe_report.md`, `llm_classify_report.md`, `llm_iv_filter_report.md`.
