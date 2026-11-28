# Recall audit of the Q2 2026 list

Date: 28 Nov 2026. Read-only audit. Nothing in `results/` was changed. No LLM was called.

## What the list is

- Pool: `data/q2-2026-decided`, 2,096 rulings decided 1 Apr – 30 Jun 2026.
- File: `results/predictions_q2_2026.csv`. The relevant list is every row with `score >= 10`
  (bands `high` and `medium`). That is **41 rulings**: 29 high, 12 medium.
- How the score is made (`src/suva/triage/`): regexes pick "candidates" (`features.is_candidate`).
  Apertus 70B reads each candidate and returns a probability, which is the score (`decide.py`).
  Non-candidates are never read. They keep a statistical estimate capped at 9.99, so they can never
  reach the list.
- Overrides and feedback are empty, so nothing is pinned by hand.

## How I checked

My own regexes, written apart from the pipeline, ran over the full text of all 2,096 rulings. The texts came
from the worktree `var/suva.db` snapshot. I checked them against `data/q2-2026-decided/decisions/*.json`:
all 2,096 lengths and Suva counts match.

Strong signals:

- Suva/CNA/INSAI in the party block
- UV/MV subject (subject area, title or Gegenstand line)
- another accident insurer in the party block, with a UV subject or 3 or more UVG citations
- Suva named in the text but not a party

Weak signals: BGE flag, five-judge panel, more than 25,000 characters, appeal (partly) upheld,
and the core topics (causality, accident definition, pension, integrity compensation, expert reports).

## Is the check too narrow? (training list)

I ran the same check on Suva's 59 positives from Q4 2025 and Q1 2026 (the xlsx):

- 43 of 59 (73 %) hit a strong signal. Suva is a party in 28 of them and the subject is UV in 43.
- The other **16 (27 %) are invalidity-insurance (IV) rulings on the merits** with no Suva or UV signal.
  So the organisers' signals miss about a quarter of what Suva writes up.
- No positive was a non-entry, a strike-off or a single-judge ruling. In those quarters 0 of 82
  procedural UV/IV rulings were picked.
- Base rates in those two quarters: UV merits 43 of 70 picked, IV merits 16 of 151, all procedural ones 0 of 82,
  Suva named only 0 of 19.
- The pipeline's own held-out scores miss 14 of the 59 positives. **All 14 are IV rulings, and Apertus
  scored each of them 5.** It catches all 43 UV positives.

In short, UV recall is very good. IV is where the misses are.

## Strong-signal hits not on the list

36 rulings hit a strong signal and are off the list:

- **23 are procedural UV/MV rulings**: non-entry, strike-off or single judge, mostly with Suva as a party.
  For example 8C_211/2026, 8C_258/2026, 8C_293/2026 (MV) and 8C_40/2026 (Mobilière, withdrawn).
  Suva never picked one of these in the training quarters. I don't recommend them.
- **10 only mention Suva.** These are criminal fraud cases (6B_456/2024, 6B_788/2025), workplace-accident
  criminal cases (6B_533/2024, 6B_940/2024), an arbitration (4A_648/2025), a foreigners' law case
  (2C_727/2025), a non-entry (9C_270/2026) and three that matter more (see the table): 8C_103/2026,
  8C_189/2026 and 4A_562/2025.
- **3 are UV rulings on the merits**: 8C_340/2025, 8C_718/2025 and 8F_22/2025.

Only one real Suva case is missing, and it is missing because of a bug (see below).

## Other direction: list entries with no strong signal

There are 4: 8C_526/2025 (score 75), 8C_72/2026, 8C_503/2024 and 8C_431/2025. All four are IV rulings
on the merits, on the structured evidence procedure, a new application, and private expert costs.
8C_503/2024 is a five-judge BGE ruling. Given the 16 IV positives in training, these are reasonable picks.
None of them looks wrong.

## Candidate misses, best first

"Read" says what the ruling is about. For rows 1–6, 10 and 17 I read the text myself. For the rest
I checked the Gegenstand line and dispositive, and the legal question comes from the pipeline's own
explanation.

| # | Case | Score | Signals | Read |
|---|------|------:|---------|------|
| 1 | 8C_340/2025 | 5.41 | Suva party, UV, partly upheld, pension + integrity compensation, 18k chars | When the insurer may close the case (Art. 19 LAA) while hearing problems are still being treated. A real Suva merits ruling. It was misread as moot (bug 1), so Apertus never read it. |
| 2 | 8C_672/2025 | 5 | Five judges, BGE flag, upheld | IV case. An appeal with a qualified electronic signature under the ATSG is admissible. This applies to every ATSG insurer, Suva included. |
| 3 | 8C_718/2025 | 5 | Generali (UV insurer) party, UV, partly upheld | Electronic filing to a cantonal insurance court, and the court registry's wrong information. The same theme as #2, in a UV case. |
| 4 | 8C_484/2025 | 5 | Five judges, BGE flag, upheld, 35k chars | IV. Recovery of child pensions paid twice (Art. 25, 53 ATSG). The ATSG recovery rules apply to Suva too. |
| 5 | 4A_283/2025 | 0.16 | UV insurer is the defendant, 27 accident-insurance mentions, partly upheld, 28k chars | Collective sickness daily allowance from the insurer that was also the UVG insurer. When does "accident-caused" incapacity end and sickness cover begin? It was never a candidate (bug 2). |
| 6 | 8C_444/2025 | 5 | Five judges, BGE flag, upheld | IV assistance contribution (FAKT2 tool) and when case law may be changed. The IV-specific topic weakens it; the panel and BGE flag strengthen it. |
| 7 | 8C_248/2024 | 5 | IV, partly upheld | Pre-injury income from the last wage or from table wages, and parallelising the two incomes. The same income-comparison theme as list case 8C_254/2025. |
| 8 | 8C_130/2026 | 5 | IV, 22k chars | Deduction from table wages above the flat 10 % (new IVV rules). This is income comparison, which UV also uses. |
| 9 | 8C_3/2026 | 5 | IV, partly upheld, 37k chars | Breach of the duty to report, retroactive cancellation of a pension and recovery. ATSG revision and recovery. |
| 10 | 8C_189/2026 | 5 | Suva named (occupational disease file), IV | Whether 100 % remaining work capacity can still be used at 60 with four years of working life left. Usability of remaining capacity is named in the pipeline's own criteria as relevant to UV. |
| 11 | 8C_454/2025 | 5 | IV, upheld | Who pays for a court expert opinion when the administrative one was not inadequate. Expert-report costs, relevant to UV. |
| 12 | 9C_538/2024 | 5 | IV, partly upheld, 25k chars | When a new multidisciplinary expert opinion is needed despite PMEDA reports. The weight of expert reports. |
| 13 | 8C_676/2025 | 5 | IV, 26k chars | Helplessness allowance (Hilflosigkeit). 3 of the 16 IV training positives were helplessness rulings. |
| 14 | 9C_336/2025 | 5 | IV, upheld | Retroactive cancellation of a helplessness allowance and recovery. |
| 15 | 8C_103/2026 | 5 | Suva named 5×, IV | The IV office's doctors against Suva's doctors, and the disability-related deduction. A factual dispute, but the Suva files are discussed. |
| 16 | 8C_714/2025 | 5 | IV, 33k chars | Disability degree from LSE tables, and work capacity in the old job after an accident. |
| 17 | 4A_562/2025 | 0.05 | Suva named, upheld, 34k chars | Sickness daily allowance (VVG): proving a breach of the duty to mitigate. Suva had refused cover first. A Q3 example summary covers the same kind of case. Never a candidate (bug 2). |
| 18 | 8C_283/2025 | 5 | Five judges | IV assistance contribution for help given by the parents. IV-specific. Only the panel speaks for it. |
| 19 | 9C_547/2025 | 5 | IV, partly upheld, 33k chars | Pre-injury income of someone still in training. |
| 20 | 8C_535/2025 | 5 | IV, partly upheld, 33k chars | From when an improvement in a psychiatric illness counts, and the income comparison. |
| 21 | 9C_597/2025 | 5 | IV, partly upheld | The cantonal court must examine every ground for reopening (procedural revision, reconsideration, revision). ATSG. |
| 22 | 8C_602/2025 | 5 | IV, upheld | When the appeal period starts after a faulty notification. ATSG procedure. |
| 23 | 8C_10/2026 | 5 | IV | Holiday and overtime pay in the pre-injury income. |
| 24 | 8C_460/2025 | 5 | IV | Pre-injury income from a job contract that was signed but never started. |
| 25 | 9C_29/2026 / 8C_347/2025 | 5 | IV | The right to a public hearing before the cantonal insurance court. |
| 26 | 8F_22/2025 | 7.05 | AXA party, UV, 17k chars | Revision request against a BGer UV judgment, rejected. Revision rulings were never picked (0 of 247). Low. |

Historically, five-judge IV rulings on the merits were picked 3 times out of 6 and other IV merits rulings
about 9 % of the time. Q2 has 92 IV merits rulings and the list holds 4 of them. At the training rate,
Suva would pick about 10, so about 6 are probably still missing among rows 2–25.

## Consider adding

1. **8C_340/2025.** A clear miss: Suva is a party, it is a UV merits ruling, and the appeal was partly upheld.
2. **8C_672/2025** and **8C_718/2025** as a pair: electronic filing in social-insurance proceedings. 8C_672 is a five-judge BGE ruling.
3. **8C_484/2025**: five judges, BGE flag, ATSG recovery.
4. **4A_283/2025**: how sickness and accident cover fit together, with the UV insurer as the defendant.
5. If the list can take more IV rulings, add **8C_444/2025** (five judges, BGE flag), then **8C_248/2024**, **8C_130/2026** and **8C_189/2026**
   (income comparison and usable remaining capacity).

Not recommended: the 23 procedural UV/MV rulings, the Suva-mention criminal and arbitration cases, and 8F_22/2025.

## Pipeline bugs seen

1. **Outcome parser reads "partly upheld, as far as not moot" as moot.** `features.outcome()` tests
   for "sans objet / gegenstandslos" before "partiellement admis". 8C_340/2025 ("Le recours est
   partiellement admis dans la mesure où il n'est pas sans objet") therefore became `moot`. That made it
   non-substantive and not a candidate, so it was capped below the cut, and its explanation wrongly says
   it has no reasoning on the merits. The same thing happened in the training quarters to 9C_507/2024 and
   8C_363/2025, which are not labelled. Fix: test the upheld and rejected wording first, or treat a ruling
   as moot only when point 1 has no upheld or rejected verb.
2. **"Krankentaggeld" is not a private-insurance area.** The `priv_ins` pattern in `features.AREAS`
   matches "Taggeldversicherung" but not "Krankentaggeld". So 4A_283/2025, 4A_562/2025 and 4A_571/2025
   fall into "other" and are never read. Their explanation says no accident insurer is involved, but in
   4A_283/2025 the defendant is the UVG insurer.
3. Minor: when point 1 of the dispositive only joins cases or resumes the proceedings, the outcome is
   `other` (for example 8C_739/2024 and 9C_117/2025). This does no harm to candidacy.
4. Not a bug, but the biggest recall lever: Apertus gives exactly 5 to 87 Q2 8C/9C rulings, all of them
   IV merits rulings. That is the same pattern that lost all 14 IV positives in the held-out quarters
   (see also `technical_report.md` §5).
