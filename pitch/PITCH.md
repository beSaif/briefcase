# Briefcase: live pitch

**Format:** one speaks, one drives. No slides. The demo is the pitch.
**Length:** 3:00, about 430 words at 145 words per minute.
**What we demo:** the Claude Design prototype, *Briefcase screens* (https://claude.ai/artifact/C5bVo6Hbz1aW4YQ28E2CEi), in play mode.
**The name, in one line:** *brief* is the summary, *case* is the ruling, and a briefcase is what a lawyer carries. Find the case, write the brief.
**Story:** 2,096 rulings in → 29 that matter → every sentence checkable → it learns your style → nothing missed → you can't tell it from your lawyer.

Rules for the speaker: face the jury, never touch the laptop, never say "can you click". The driver is already there.
Rules for the driver: click on the **bold** words in the script, not before. If anything breaks, paste the rescue link from the [cue sheet](cue-sheet.md) and say nothing.

---

## The script

**0:00 · Cold open** · *Start screen, holding on the case with its tag*

> Every week the Federal Supreme Court decides about 160 rulings.
> Suva's lawyers read them all, to find the few that matter.
> Then they write a brief for each one. In German. And in French.
> That's days of work, every month.
>
> So we built the colleague who does the first pass.
> It finds the case. It writes the brief.
> We called it **Briefcase**.

*Driver clicks the briefcase: it drops in, the tag falls off and lands as the title. Let it finish. One second of silence.*

> Every case, briefed.

**0:20 · The list** · *Driver clicks **Start**. The rulings sort themselves while the speaker talks.*

> April to June: 2,096 new rulings.
> Briefcase says **29** matter to Suva.

*Driver clicks **Show the 29**.*

> Each one tells you why, in one line. Suva is a party. Set for publication. Appeal upheld.
> Those are Suva's own triage rules, not ours.

*Driver opens the 5th card: "Accident or not? Fall mentioned only later".*

**0:35 · Read a ruling**

> A gardener hurt her back lifting a tree.
> Only after Suva refused to pay did she say she fell.
> Here's the brief.

*Driver clicks **a sentence** in the summary. Its passage lights up on the right.*

> Click any sentence. Its passage in the ruling lights up.
> Every line of the brief points back to the case.

**0:50 · Try to fool it** (the wow moment)

> Lawyers don't trust a summary they can't check.
> So let's lie to it.

*Driver: **Edit text** → tap the chip "Ein Zeuge sah den Sturz." → **Check**. Red banner. Driver clicks **Show**.*

> We added one sentence: a witness saw the fall.
> Briefcase flags it. And it shows you the line from the ruling: the witness saw nothing.

*Driver: **Delete flagged sentences**.*

> Gone.

**1:15 · It learns your house style**

> The French brief is not a translation. It's written for French readers.

*Driver opens the **French** tab.*

> But it says "CNA". Suva's lawyers write "Suva".

*Driver: **Edit text** → replace both "CNA" with "Suva" → **Check**. Yellow note: "Saved as house style".*

> One edit. Now it's a rule.

**1:35 · Case closed**

*Driver: **Looks good. Approve**. The briefcase opens and a highlighted page comes out.*

> Case closed. Brief filed. German and French go out together.

*Driver: **Next ruling**.*

> Next case. A French ruling that says "CNA" twelve times.
> The brief says Suva. It learned from two minutes ago.

**1:55 · Nothing missed?**

*Driver: **All rulings** → **Nothing missed?***

> Missing a ruling is worse than flagging an extra one.
> So we tested Briefcase on Suva's own list, October to March.
> It put **57 of 59** in its top 100. The 2 it missed are both disability insurance. We know where to look.

*Driver: header → **Settings**, untick "Hide procedure-only rulings". Counter: "10 more than before".*

> And if Suva's idea of "important" changes, a lawyer changes it. With one tick.

**2:20 · The blind test** (the jury moment)

*Driver opens **Blind test** (no button leads there yet: paste the link from the cue sheet, or add a link on the Done screen).*

> Last one. Same ruling, two briefs.
> One was written by Suva's lawyer. We never saw it.
> The other one is Briefcase.
> Hands up if you think the lawyer wrote A.
> … And B?

*Driver waits for hands, then clicks **Reveal**.*

> B is the lawyer. Both cover the same five key points.
> Ours is 180 words. Theirs is 315.

If most hands went to B, add: *"You guessed it from the length. Not from the law."*

**2:45 · Close**

> Apertus reads every ruling and writes every brief.
> Open weights, running on Swiss servers. No closed API anywhere.
> 2,096 rulings in. 29 that matter.
>
> **Briefcase. Every case, briefed.**

*Driver goes back to the Start screen and takes their hands off the laptop.*

---

## Where the name comes back

Say these words as written. They're what makes the name stick, so don't swap in synonyms.

| Moment | Line | On screen |
|---|---|---|
| Cold open | "It finds the case. It writes the brief. We called it Briefcase." | the case drops, its tag lands |
| Tagline | "Every case, briefed." | under the logo |
| Read a ruling | "Every line of the brief points back to the case." | passage lights up |
| Approve | "Case closed. Brief filed." | the case opens, a page comes out |
| Next ruling | "Next case." | 2 of 29 |
| Close | "Briefcase. Every case, briefed." | logo |

## The 3 numbers we say out loud

Re-check these after the last pipeline run. Apertus now sets every score, so these are its numbers.

| Number | Meaning | Source | Status |
|---|---|---|---|
| 2,096 | rulings **decided** Apr to Jun 2026 | `data/q2-2026-decided`, the app's default pool | ✅ what the Reading screen counts to. By **publication** date it's 2,011 (`data/q2-2026`) |
| 29 | rulings marked Important | the real app: band "high" (Apertus score ≥ 50) in the default pool (`q2-2026-decided`, 2,096 rulings) | ✅ what the app's Reading screen and "Show the 29" show. ⚠️ The prototype still says 43 |
| 41 | rulings on the submitted list | Important 29 + Maybe 12 (Apertus score ≥ 10), `results/predictions_q2_2026.csv` | ✅ not said out loud; the answer if asked "how many would you send Suva?" |
| 57 of 59 | Suva's Oct 2025 to Mar 2026 cases in the top 100, scored by a model that hadn't seen that quarter | `results/triage_eval.json`, pooled recall@100 = 0.966; the 2 misses are 8C_450/2025 and 9C_311/2025, both IV | ✅ what the app's track record shows |

"About 160 a week" is 2,096 over 13 weeks.

## Say the caveat before they ask

- **The ranking:** Apertus does set the score, but it doesn't read all 2,096. Rules set aside the clearly irrelevant ones; Apertus reads the 137 left and decides. If asked, say exactly that.
- **The check:** in the prototype the "found / contradicts" check runs on a fixed sentence list for this one ruling. The real build checks, without a model, that every cited consideration and article exists in the ruling and that the stated outcome matches the operative part. It does not check each sentence's content. No embedding model is used.
- **SharePoint:** the Done screen says "on SharePoint". Unless that export is real, the speaker skips it, as the script already does.

## Likely jury questions

1. **"How do we know the brief is right?"** Every consideration the brief cites is marked in the ruling, one click away. Citations, articles and the outcome are checked against the ruling automatically, and on 43 held-out cases none of the 299 cited considerations was missing from its ruling. Whether the content is right is still the lawyer's read: the brief is a draft.
2. **"What does Apertus actually do?"** It reads the 137 shortlisted rulings and sets their scores, writes the case note and both briefs, repairs flagged problems, and answers Ask Apertus. No other model runs in the product. (Keep this true to the build.)
3. **"Why did you miss 2?"** Both (8C_450/2025, 9C_311/2025) are disability insurance (IV) cases with Suva in the background. We can add a rule for it; the bigger "Maybe" list is how we keep recall high.
4. **"Is French really not a translation?"** Both are written from the ruling, each in its own legal register. Show the French tab: "consid." and "TF", not "E." and "BGer".
5. **"Does it learn from corrections?"** Yes. Briefs a lawyer edits or approves become preferred style examples for the next brief. A "not important" call is logged as Suva's label for the next training run.
6. **"Can it run at Suva?"** Open weights, no outside API, one container. Azure Switzerland North or on-prem.
7. **"What's next?"** Real Apertus scoring on the full list, sentence checks on every brief, and learning from the "Not important" clicks.

## Rehearsal checklist

- [ ] Run it twice with a stopwatch. If you're over 3:00, cut "Nothing missed → Settings" first, then the "Next ruling" line.
- [ ] Driver: practise the CNA → Suva edit. Both "CNA" must go or the rule won't save.
- [ ] Speaker: learn the six name lines by heart. Everything else can be loose.
- [ ] Decide who answers questions: the speaker takes the product ones and the driver takes the model ones.
