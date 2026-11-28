# Briefcase: 5-minute talk script

One speaks, one drives. Conversational: say it in your own words, but the **bold lines are the solution**. Say those as written.
*Italics = what the driver shows.* About 750 words, so about 5 minutes.

---

### 1 · Who we are, what Suva needs (0:00)

*Start screen.*

Hi, we're team Ctrl+Free, and this is **Briefcase**. We took the Suva challenge.

Every quarter the Federal Supreme Court publishes about 2,000 rulings. Suva's lawyers read them all, pick the 30 or so that matter for accident insurance, and write a brief for each one, in German and in French. Until now, all of that was done by hand.

We wanted it faster and accurate, and **deterministic wherever it can be, with Apertus only where you actually need to read the law.**

### 2 · First, the result (0:30)

*Driver opens **Nothing missed?***

We start with what we learned, because it shaped everything else.

We blind-tested on Suva's own lists for Q4 2025 and Q1 2026. **Each quarter was ranked by a model that had never seen that quarter's picks.** Out of about 4,000 rulings, this screen shows how many of Suva's picks we caught.

**In Q4, 20 of Suva's 28 are in our top 30. In Q1, 19 of 31.** By the top 100 it's almost all of them.

And the ones we miss? Almost all disability insurance. Suva picks only about one in ten of those, so even for a lawyer they're the hard call. We know exactly where we're weak, and that's a good thing.

### 3 · How we got there: the architecture (1:10)

*Driver opens **Architecture**.*

The data was noisy. The signals contradicted each other: "Suva is a party" looked strong, but it was just the subject area in disguise. So we tried things and threw a lot away.

Just asking Apertus "is this relevant?" said yes to almost everything. Nearest neighbour, "does it look like a past pick?", was unclear and inconsistent, so we dismissed it. Suva collects rulings that add something new, and a ruling that looks like an old pick is often just a repeat.

What worked is three steps:

1. **A deterministic rule gate: social-insurance chambers, accident or disability insurance, decided on the merits. It keeps every single Suva pick, and leaves 98 of 2,096 rulings this quarter.**
2. **For those, Apertus writes a legal-point card: does the court refine a rule, or only apply settled law? That's the signal that separates Suva's picks.**
3. **Then Apertus as a judge: it compares each ruling with the closest rulings Suva already picked, and their Suva summaries.**

A small model fitted on Suva's lists turns those answers into one score. So it's noise filtered out, signal kept, and **every score can be explained, factor by factor.**

### 4 · The 29 rulings (2:00)

*Driver: **Rulings** → the list → open a card.*

So for April to June: **29 rulings matter to Suva**. Each card says why, in one line.

*Driver opens a ruling.*

Here's how a lawyer sees it. The brief on the left, the original ruling on the right. **Every consideration the brief cites is marked in the ruling, one click away.** And it's checked without a model: citations, articles, outcome. On 43 held-out cases, none of 299 cited considerations was missing.

### 5 · Terminology and writing style (2:30)

The challenge in legal writing is that terminology is strict. "Suva", not "CNA". "Consid.", not "E.". So we built that in:

**A German–French terminology table, 130 pairs mined from Suva's own summaries, plus Suva's house-style rules and few-shot examples from their 55 briefs.** And the French brief isn't a translation. It's written from the same checked notes, in French legal language.

### 6 · The feedback loop (2:55)

*Driver: **Edit text** → fix a term → save → the lesson appears.*

**Here's the learning mechanism. The lawyer edits a brief. Apertus splits the edit into its separate changes, sorts each into fact, terminology, style or structure, and proposes a rule.**

**The lawyer decides: keep the rule, or "only this ruling". Nothing is used until a lawyer confirms it.** Fact fixes never become rules, because the next ruling has other facts.

*Driver opens **Lessons**.*

Kept rules go into every new brief. Approved briefs become the preferred examples. And "not important" on a ruling counts as Suva's call the next time the model is trained. **The more Suva uses it, the more it writes like Suva.**

We read the summaries ourselves. They're good drafts, but they're drafts: the lawyer still signs.

### 7 · Lawyer or AI? (3:40)

*Driver opens **Lawyer or AI?***

So, can Apertus write like a Suva lawyer? Let's test you. Same ruling, two briefs. One is by Suva's lawyer. We never showed it to the model. The other is Apertus.

Who thinks A is the lawyer? … And B?

*Wait for hands. Reveal.*

*(If they got it wrong:)* That one was Apertus. You read it as a lawyer's brief.
*(If they got it right:)* You're right. Most people decide by length, not by the law.

### 8 · Ask Apertus (4:20)

*Driver types in the chat: "Which ruling deals with a fall mentioned only after Suva refused to pay?"*

Last thing. Lawyers don't want to click through dashboards. So you just ask. **Apertus searches the rulings, opens the right one with its brief, and every case number in the answer is checked against the database.**

### 9 · Close (4:40)

*Back to the start screen.*

**Apertus reads, scores and writes. Open weights, on Swiss servers, in one container that runs on-premise at Suva.**

2,000 rulings in, the 29 that matter out, briefed in German and French, and it learns from every correction.

**Briefcase. Every case, briefed.**

---

## Numbers to have ready (from the repo)

| Said | Value | Source |
|---|---|---|
| Rulings Apr–Jun 2026 | 2,096 decided | `data/q2-2026-decided` |
| Important | 29 | app list, band "high" |
| Through the rule gate | 98 of 2,096 (labelled quarters: 220, all 59 picks kept) | `analysis/relevance_learning/README.md` |
| Top 30, held out | Q4 2025: 20 of 28 · Q1 2026: 19 of 31 | `results/relevance_eval.json` |
| Top 100 | read the exact count off the **Nothing missed?** screen before going on stage | app |
| Terminology table | 130 DE↔FR pairs | `technical_report.md` §2.2 |
| Citations checked | 0 of 299 missing, 43 held-out cases | `results/summary_eval.json` |

## If asked

- **"Is the brief always right?"** No. Citations, articles and outcome are checked automatically. Content isn't. Our own audit found slips like real facts in the wrong place, so a lawyer checks every brief.
- **"Why not just ask Apertus if it's relevant?"** We tried five prompt versions. They only traded recall for precision. Describing *how the court reasoned* is what separated the picks.
- **"Did you use Apertus to judge the summaries?"** We tried. It preferred ours over Suva's own, and it also preferred plain zero-shot output, so we don't count that as evidence.
