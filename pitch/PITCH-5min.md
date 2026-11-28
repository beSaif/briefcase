# Briefcase: the 5-minute live pitch

**Format:** one speaks, one drives. No slides. The live app is the pitch.
**What we demo:** the real build, [besaif-briefcase.hf.space](https://besaif-briefcase.hf.space/#/start), in English UI.
Everything shown here works in the build. Nothing is staged.
**Length:** 5:00. About 640 spoken words at 145 a minute, leaving room for clicks and pauses.
**Story:** 2,096 rulings in → 29 that matter → the law, read like a lawyer → every line checkable →
you fix it once, it learns → nothing missed → it runs at Suva.

**The two rulings:**

| Ruling | Why we use it |
|---|---|
| **8C_686/2025** (rank 11, Suva wins) | The demo ruling. A gardener lifted a tree, then said she fell, but only after Suva refused to pay. It turns on *Aussagen der ersten Stunde* (BGE 121 V 45), a rule every social insurance lawyer knows. The French brief has a real slip ("un glissade") we fix live. |
| **8C_254/2025** (rank 2, five judges, Suva wins) | Named in one breath. The ruling of the quarter: the 2024 flat 10% deduction from disability insurance (Art. 26bis Abs. 3 IVV) does not carry over to accident insurance. Written in Italian, briefed in German and French. |

Speaker: face the jury, never touch the laptop, never say "can you click".
Driver: click on the **bold** words, not before. If something breaks, use the rescue in the cue table and say nothing.

---

## The script

**0:00 · Cold open** · *Start screen, the briefcase holding with its tag*

> Every quarter the Federal Supreme Court puts out about two thousand rulings.
> Suva's legal service reads them all to find the thirty or so that matter.
> Then a lawyer writes a brief for each one. In German. And in French.
> That's days of work, every quarter.
>
> So we built the colleague who does the first pass.
> It finds the case. It writes the brief.
> We called it **Briefcase**.

*Driver clicks the briefcase. Let the animation finish. One second of silence.*

> Every case, briefed.

**0:30 · The quarter** · *Driver clicks **Start**. The reading screen counts the rulings.*

> April to June: 2,096 rulings.
> Rules from Suva's own triage set most of them aside straight away.
> Apertus reads the 137 that are left, and decides.

*The list lands.*

> **29** important. 12 maybe.
> Every card says why, in one line, and the legal question first.

**0:55 · The ruling of the quarter** · *Driver points the cursor at card #2, 8C_254/2025. Doesn't open it.*

> Number two is the one every accident insurer was waiting for.
> Since 2024, disability insurance takes a flat ten percent off the income you could still earn.
> Does that carry over to accident insurance?
> In June, five judges said no. Suva won.
> That ruling is in Italian. Briefcase briefed it in German and French.

**1:20 · Read a ruling** · *Driver types **686** in the filter and opens 8C_686/2025.*

> Now a smaller one, because it shows how Briefcase reads.
> A gardener hurt her back lifting a tree.
> Lifting a tree is not an accident in law. A fall is.
> She only mentioned the fall after Suva refused to pay.
> Then the hospital changed its own report to say "after a fall".
> The cantonal court believed her.
> The Federal Court went with what she said first. They have a name for it:
> *Aussagen der ersten Stunde*. What you say first counts more.

*Driver points at the score.*

> Briefcase gives it 75. And that rule is the first thing in its brief.

**2:00 · Check it** · *Driver clicks the cited consideration **E. 3.3** in the German brief. The ruling on the right jumps to it, marked.*

> Lawyers don't trust a summary they can't check.
> So every consideration the brief cites is marked in the ruling. One click, and you're there.
> Briefcase also checks the articles and the outcome against the ruling, every time.
> Whether the reading is right stays your call. It's a draft, and it says so.

**2:25 · French, and a fix** · *Driver opens the **French** tab.*

> The French brief is not a translation.
> It's written from the same notes, in French legal language: consid., LPGA, TF.
> But there's a slip. "Un glissade". Glissade is feminine.

*Driver: **Edit text** → change both "un glissade" / "aucun glissade" to "une glissade" / "aucune glissade" → **Save**. The checks run again.*

> I fix it and save. The checks run again on my text.

*A few seconds later: "1 lesson from your edit could apply to other rulings." Driver clicks **Review** → **Keep as rule**.*

> And Briefcase asks: is this a rule, or just this ruling?
> A rule. Now every new French brief gets it right.

**3:05 · Case closed** · *Driver clicks **Looks good. Approve**.*

> Case closed. Brief filed. German and French go out together.

**3:15 · Overrule it** · *Driver goes back to the list → **Maybe** → opens 8C_72/2026 → **Not important**.*

> And when Briefcase is wrong about a ruling, you say so.
> This one is a disability pension with no accident angle. Not important.
> The next time the model is trained, that counts as Suva's call.

**3:35 · Next to Suva's own brief** · *Driver opens 8C_178/2025 (summarised before the pitch) → **Suva's own** toggle, then back to **Briefcase**.*

> This one is from last July. Suva's lawyer briefed it.
> The model never saw that brief.
> Here's theirs. Here's ours. Same ruling, same points. You decide which one you'd sign.

**4:00 · Nothing missed?** · *Driver: header → **Nothing missed?***

> Missing a ruling is worse than flagging an extra one.
> So we tested it on Suva's own lists, October to March.
> Each quarter was ranked by a model that had not seen it.
> Of Suva's 59 rulings, 57 were in our top hundred.
> The two we missed are both disability insurance. We know where to look.

**4:30 · Close** · *Driver goes back to the Start screen and takes their hands off the laptop.*

> Apertus reads every ruling on the shortlist, sets the score, and writes both briefs.
> Open weights, on Swiss servers. No closed API anywhere.
> One container. It runs at Suva, on-prem.
>
> 2,096 rulings in. 29 that matter. Every brief checkable.
>
> **Briefcase. Every case, briefed.**

---

## Where the name comes back

Say these as written. They make the name stick.

| Moment | Line |
|---|---|
| Cold open | "It finds the case. It writes the brief. We called it Briefcase." |
| Tagline | "Every case, briefed." |
| Approve | "Case closed. Brief filed." |
| Close | "Briefcase. Every case, briefed." |

## The law behind the lines (read before going on stage)

So the speaker can answer a follow-up from a Suva lawyer without guessing.

**8C_686/2025 (20 May 2026, three judges, Suva appealed and won)**
- Art. 4 ATSG: an accident needs a sudden, *unusual external factor*. Straining your back lifting
  something heavy at work usually lacks that. A slip and fall has it. So fall or no fall decides the case.
- Lumbago is not on the Art. 6 Abs. 2 UVG list of injuries covered without an accident, so there is no fallback.
- E. 3.3: the person claiming has to make the accident credible. The standard is *überwiegende
  Wahrscheinlichkeit* (more likely than not), and contradictory first and later accounts are weighed
  with *Aussagen der ersten Stunde* (BGE 121 V 45 E. 2a).
- E. 4: the first emergency report and the claim form mention no fall. Her first hospital report also
  says the back had hurt for about two weeks. The hospital rewrote its report after she intervened. The
  witness didn't see the fall himself; he heard her say she slipped. The St. Gallen court still found a fall.
- Result: *Beweislosigkeit*. If neither version can be shown, the claimant bears it. Suva's objection
  decision stands.

**8C_254/2025 (23 June 2026, five judges, Italian, Suva (INSAI) appealed and won)**
- Since 1 Jan 2024, Art. 26bis Abs. 3 IVV takes a flat 10% off the statistical invalid income (20% if
  someone can work at 50% or less). Art. 26 IVV also lifts a low pre-accident income ("Parallelisierung").
- The Ticino court applied both by analogy and gave a 13% accident pension. The Federal Court said no:
  the UVG has no delegation clause like the one in Art. 28a IVG, there is no gap for a judge to fill,
  and an accident pension starts at 10% disability against 40% in disability insurance (Art. 18 Abs. 1 UVG).
  If that should change, it's Parliament's job.

**Don't say** that Suva picked either ruling. April to June is the hold-out quarter, so we don't know.

## The numbers we say out loud

| Number | Meaning | Source |
|---|---|---|
| 2,096 | rulings decided Apr to Jun 2026 | `data/q2-2026-decided`, the app's default pool |
| 137 | rulings left after the rules, read by Apertus | the triage run |
| 29 + 12 | Important + Maybe | `results/predictions_q2_2026.csv` |
| 75 | 8C_686/2025's score | the app |
| 57 of 59 | Suva's Oct 2025 to Mar 2026 rulings in our top 100 | `results/triage_eval.json`; misses 8C_450/2025 and 9C_311/2025, both IV |

If asked for the top-30 numbers: Q4, 20 of 28; Q1, 17 of 31.

## Likely jury questions

1. **"How do we know the brief is right?"** Every cited consideration is marked in the ruling. Citations,
   articles and the outcome are checked automatically. On 43 held-out cases, none of the 299 cited
   considerations was missing from its ruling. The content is still the lawyer's read: it's a draft.
2. **"What does Apertus actually do?"** It reads the 137 shortlisted rulings and sets their scores, writes
   the case note and both briefs, repairs flagged problems, finds lessons in edits, and answers Ask Apertus.
   No other model runs in the product.
3. **"Why only 17 of 31 in the top 30 in Q1?"** Suva's picks below our 30 are mostly disability insurance
   cases with Suva in the background. The top 100 catches 57 of 59, and the Maybe band is how we keep recall high.
4. **"Is French really not a translation?"** Both are written from the same checked notes and the ruling,
   each with its own few-shot examples written natively in that language.
5. **"Does it learn?"** Approved and edited briefs become style examples. Edits turn into rules once a
   lawyer keeps them. "Not important" becomes a training label.
6. **"Can it run at Suva?"** Open weights, no outside API, one container. On-prem or air-gapped; there's
   also an Azure Switzerland North setup.

## Cue table (for the driver)

| When the speaker says… | Driver does… | Rescue |
|---|---|---|
| "We called it Briefcase." | Click the briefcase, hands off | reload `/#/start` |
| "April to June…" | **Start**, hands off while it counts | `/#/` |
| "Number two is the one…" | Hover card #2 (8C_254/2025), don't open | |
| "Now a smaller one…" | Filter **686** → **Read** | open `/#/d/` + 8C_686/2025 from search |
| "…gives it 75." | Hover the score | |
| "…can't check." | Click **E. 3.3** in the German brief | |
| "…not a translation." | **French** tab | |
| "Glissade is feminine." | **Edit text**, fix both, **Save** | |
| "…is this a rule…?" | **Review** → **Keep as rule** | if no lesson shows within 10 s, skip the line; the speaker goes to "Case closed" |
| "Case closed." | **Looks good. Approve** | |
| "…you say so." | List → **Maybe** → filter **8C_72** → **Read** → **Not important** | |
| "This one is from last July." | Search **8C_178/2025** → open → **Suva's own**, then **Briefcase** | |
| "Missing a ruling…" | Header → **Nothing missed?** | |
| "Every case, briefed." | Back to Start, hands off | |

## Before going on stage

- [ ] Run against a **fresh** state: 8C_686/2025 not yet approved, the French slip still there, 8C_72/2026 still Maybe.
      If you rehearsed on the live Space, reset it (or run locally from a clean `var/`).
- [ ] **Summarise 8C_178/2025 beforehand.** Live it takes a minute or two.
- [ ] The lesson scan runs in the background after Save. Rehearse it twice and time it. If it's slower than
      10 seconds on stage, cut the "is this a rule" line.
- [ ] Laptop on power, Do Not Disturb, zoom 100%, other tabs closed. The demo video is ready as a backup.
- [ ] Run it twice with a stopwatch. If over 5:00, cut "Overrule it" first, then "Next to Suva's own brief".
- [ ] Speaker: learn the law section well enough to answer one follow-up on each ruling.
