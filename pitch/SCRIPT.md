# Briefcase: pitch script

About 3:30 spoken (~520 words). Headings follow the agreed structure.

---

## Team

> We are Ctrl+Free: Saifudeen, Jumainah, Wolfram, Abhinav and Ahmed.

## Product name

> This is **Briefcase**. It finds the case, and it writes the brief.

## The problem (Wolfram)

> Every quarter the Federal Supreme Court publishes about 2,000 rulings.
> Suva's legal service picks the 30 or so that matter for accident insurance,
> and writes an internal summary of each one, in German and in French.
> So far that has been done by hand. Our goal was to make it faster
> without missing a ruling that matters.

## Finding

> We blind-tested the relevance scoring on Suva's own lists for Q4 2025 and Q1 2026:
> fitted on one quarter, tested on the other, on more than 4,000 rulings.
> In the top 100 we found 57 of Suva's 59 rulings.

### Domain filter

> First, a rule filter: social-insurance chambers, accident or disability insurance,
> decided on the merits. It cut 3,935 rulings to 220 and kept every one of Suva's 59 picks.

### Two-step selection: Q4 and Q1

> Inside those 220 is the hard part: which accident rulings does Suva skip,
> which disability rulings does it pick?
> The data was noisy. The parameters we learned on Q4 contradicted the ones from Q1.
> Every simple approach broke in one of the two quarters.

### What we tried

> We asked Apertus directly, with Suva's criteria, and narrowed the prompt five times.
> It only traded recall for precision: one version said yes to 202 of 220 rulings.
> We tried a nearest-neighbour approach: is this ruling close to what Suva picked before?
> We dismissed it. The signals were unclear and inconsistent, because Suva collects rulings
> that add something new. A ruling close to an earlier pick is often just a repeat.
> We kept what we learned and built it into a feedback loop.

## Our solution

> So we stopped asking what a ruling is about, and started asking how the court reasoned.

- **A set of questions to separate signal from noise.**
  > For each ruling Apertus answers a fixed set of questions: does the court refine a rule,
  > or only apply settled law? Does it review in full, or only for arbitrariness?
- **Apertus as the judge, making the final call.**
  > Then Apertus compares the ruling with the closest rulings Suva already picked, and their summaries,
  > and judges: new aspect, or the same thing again?
  > Within accident insurance, ranking quality went from chance, AUC 0.50, to 0.73 in one direction
  > and 0.75 in the other. The first signal that held up both ways.
- **Q2 test.**
  > On Q2 2026, Briefcase ranked all 2,096 rulings and marked 29 as important.
  > For each of those it writes the summary.

## Summarisation

> Our team read every summary. Suva's summaries are not just shorter rulings.
> They are driven by Suva's information needs: the legal point, the rule, what it means for the insurer.
> So Apertus first writes a case note where every point carries a verbatim quote from the ruling,
> and code checks the quote is really there.
> German and French are each written from that note. Neither is a translation.
> Both use Suva's own terminology, 130 term pairs taken from Suva's summaries.

## Success story (Abhinav)

> - Held out: 20 of 28 Suva rulings in our top 30 for Q4, 19 of 31 for Q1.
> - Summaries tested on 43 rulings we never saw Suva's version of:
>   none of the 299 cited considerations is missing from its ruling,
>   and all 86 texts state the outcome correctly.
> - And every lawyer's edit or verdict goes back into the next fit.

## Architecture

> - **Collect:** 7,780 rulings, three quarters of history plus Q2.
> - **Rank:** rule filter, Apertus's answers and judgement, one relevance score with its reason.
> - **Brief:** German and French summaries, checked against the ruling, then reviewed by the lawyer.

### Deployment

> And it is agnostic enough to run anywhere: one Docker container, one Apertus endpoint.
> On-premise, air-gapped or Swiss cloud. Only the endpoint changes, not the code.

> **Briefcase. Every case, briefed.**

---

## Check before you say it

- **"57 of 59 in the top 100"** comes from the earlier triage evaluation (`results/triage_eval.json`). The current relevance model's published numbers are top 30 (20/28 Q4, 19/31 Q1) and AUC. If the top-100 figure must be the relevance model's, re-check it first.
- **"Set of cautions"** in the notes became "a set of questions" (the legal-point card). Change it back if you meant criteria given to Apertus.
- **"29 determinants on the embedding"** isn't in the script: nothing in the repo matches it. The final score uses 11 answers. Tell me what the 29 refers to and I'll put it back.
- **The summary numbers** (299 considerations, 86 outcomes) were measured before the final hardening, on the 43 held-out cases.
