# Briefcase: 5-minute live pitch (v2, the team's running order)

One speaks, one drives. **Bold lines with ★ are the core of the solution: say them as written.**
Everything else is loose: say it in your own words. Roughly 680 spoken words, about 4:40 plus clicks.

---

**0:00 · Who we are** · *Start screen*

> Hi, we're Ctrl+Free, and we took the Suva challenge.
> Every quarter the Federal Supreme Court puts out about two thousand rulings.
> Suva's legal service reads them, picks the thirty or so that matter for accident insurance,
> and writes a brief for each one. In German and in French. By hand.
> That's days of work, every quarter.
> We wanted it faster. And we wanted it accurate.
>
> ★ **So we built Briefcase. It finds the case. It writes the brief.**

**0:25 · Does it miss anything?** · *Driver: Start → reading screen → Nothing missed?*

> First the question that matters most.
> ★ **Missing a ruling is worse than flagging an extra one.**
> So we tested blind. Suva gave us their picks for October to March.
> We ranked each quarter with a model that had never seen that quarter's picks.
> About four thousand rulings. Suva picked 59.
> ★ **56 of the 59 are in our top hundred. For Q4, every single one.**
> In the top 30: 20 of 28 in Q4, 19 of 31 in Q1.
> The few we miss are disability insurance cases, where Suva is only in the background. We know where to look.

**1:05 · How it works** · *Driver: Architecture tab*

> Honestly, the data fought us.
> Signals that looked strong contradicted each other.
> "Suva is a party" looked like the best clue, but it was just the accident-insurance effect in disguise.
> We asked Apertus straight out: is this relevant? It said yes to 202 of 220.
> We tried nearest neighbours: find rulings that look like Suva's old picks. We dropped it.
> Suva collects what's new. A ruling that looks like an old pick is often just a repeat.
>
> So we split the job.
> ★ **First, deterministic rules: the right chamber, accident or disability insurance, decided on the merits.
> That takes 2,096 rulings down to 98, and in our test quarters it kept every one of Suva's picks.**
> ★ **Then Apertus as the judge. It doesn't guess "relevant". It writes down how the court reasoned:
> does it refine a rule, or just apply settled law? And it compares the ruling with Suva's own closest picks and their briefs.**
> A small model turns those answers into a score from 0 to 100, and every score comes with its reasons.

**1:55 · The quarter** · *Driver: Rulings*

> April to June.
> ★ **29 important, 12 maybe.**
> Every card says why in one line, with the legal question first.

**2:05 · Read a ruling** · *Driver: filter 686 → Read 8C_686/2025*

> This is the view a lawyer gets: the assessment, the brief, and the original ruling right next to it.
> A gardener hurt her back lifting a tree.
> She only mentioned a fall after Suva refused to pay.
> The court went with what she said first, *Aussagen der ersten Stunde*. That's the first line of the brief.
>
> *Driver clicks E. 3.3 in the German brief.*
>
> ★ **Every consideration the brief cites is marked in the ruling. One click, and you're there.**
> Lawyers don't trust a summary they can't check.

**2:35 · Terminology and writing** · *Driver: French tab*

> And this is where we found what really matters: the law has fixed terms.
> ATSG in German is LPGA in French. Get that wrong once and a lawyer stops reading.
> ★ **So the terminology is deterministic, not left to the model: a German–French term table,
> 130 pairs mined from Suva's own briefs. Statute names are fixed in code.
> And articles, considerations and the outcome are checked against the ruling every time.**
> ★ **The French brief is not a translation.** Both are written from the same checked notes,
> each with Suva's own examples in that language.
>
> We read every brief Apertus wrote. The law held up. The style didn't: too much backstory, too many dates.
> So we measured Suva's 55 briefs. Length follows the size of the ruling, and there are almost no dates.
> That's in the writing rules now too.

**3:15 · The feedback loop** · *Driver: Edit text → "un glissade" to "une glissade" → Save*

> And when something is off, you fix it once.
> "Un glissade". Glissade is feminine. Fix it, save, and the checks run again on my text.
>
> *A few seconds later the lesson appears. Driver: Review → Keep as rule.*
>
> ★ **Briefcase asks: is this a rule, or just this ruling? Keep it as a rule, and every new French brief gets it right.**
>
> *Driver: Learning tab.*
>
> ★ **That's the feedback loop. Edited briefs become style examples. Kept edits become rules.
> And when a lawyer marks a ruling "not important", that becomes Suva's label the next time the score is trained.**
> Every rule is listed here, and you can switch any of them off.

**3:55 · Lawyer or Apertus?** · *Driver: Lawyer or AI?*

> So can Apertus write like a Suva lawyer? Let's test you.
> Two briefs of the same ruling. Suva's legal service wrote one.
> Apertus wrote the other, without ever seeing Suva's.
> Which one is Suva's? A or B?
>
> *Jury answers. Driver clicks their pick.*
>
> If wrong: "That one was Apertus. It passed for a Suva lawyer."
> If right: "Right. But it wasn't easy, was it?"

**4:20 · Just ask** · *Driver: the briefcase button bottom right → "Which rulings deal with causality?" → click a case number in the answer*

> Last thing. Not everyone wants to click through a dashboard, and not everyone can.
> So you can just ask.
> Apertus searches the rulings, answers, and every case number it names is a link.
> One click and you're in the ruling, with its brief.

**4:40 · Close** · *Driver: back to Start, hands off*

> ★ **Apertus does the core work: it judges the rulings, writes both briefs, learns from the edits and answers questions.
> Open weights, no closed API. One container, running on-prem at Suva.**
>
> ★ **2,096 rulings in. 29 that matter. Every brief checkable.
> Briefcase. Every case, briefed.**

---

## If you run long

Cut in this order: the writing-style paragraph (2:35), then "Just ask", then the nearest-neighbour lines.
Never cut: the recall numbers, the rules + Apertus-as-judge split, the citation click, the feedback loop.

## The numbers, and where they come from

| Said | Source |
|---|---|
| 56 of 59 in top 100 (Q4 28/28, Q1 28/31) | current relevance scores, `results/relevance.jsonl` against Suva's labels |
| top 30: 20 of 28 (Q4), 19 of 31 (Q1) | `results/relevance_eval.json`, held out |
| 202 of 220 | zero-shot prompt v1, `analysis/relevance_learning/README.md` |
| 2,096 → 98, gate keeps all 59 picks | same README |
| 29 important + 12 maybe | `results/predictions_q2_2026.csv` |
| 130 DE↔FR term pairs, 55 Suva briefs | `technical_report.md` §2.2 |

The older deck slide still says **57 of 59** and **17 of 31**: those are from the triage model before
relevance scoring replaced it. Check which build is on the Space before going on stage, and use the
numbers the Nothing missed? screen shows.

## Before going on stage

- [ ] Fresh state: 8C_686/2025 not approved, the French slip still in, no rule kept yet.
- [ ] Ask Apertus needs a live Apertus connection on the Space. Try the causality question once beforehand.
- [ ] The quiz opens with the hardest rulings. Play the first round yourself once so you know the answer.
- [ ] The lesson after Save takes a few seconds. If it isn't there within 10 s, skip to the Learning tab.
