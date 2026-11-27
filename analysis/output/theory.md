# Why Suva's legal team picked these cases: working theory (Phase A)

Data: 5,684 Federal Supreme Court decisions dated 1 Jul 2025 – 31 Mar 2026 (`data/train`).
Labels: 59 in-scope rulings from Suva's xlsx (2025 Q4 + 2026 Q1) plus 23 Q3/2025 rulings that only have an example summary.
Reproduce: `analysis/labels.py` → `analysis/features.py` → `analysis/hypotheses.py` (full tables in `hypotheses.md`); `analysis/funnel.py <split>` applies the gate to a test folder.

## 0. What a "quarter" means (this changes the test set)
- Suva's quarter is the **decision date**: 59/59 rows match the decision-date quarter, only 39/59 match the publication quarter.
- "Erstellt" (when the lawyer logged it) falls a few days to weeks after publication. So Suva logs a ruling once it is published, but files it under the quarter it was *decided* in.
- **Consequence for Q2/2026:** the pitch says "published 1 Apr – 30 Jun". Suva's own sheet, though, groups by decision date. **Score both `data/q2-2026` and `data/q2-2026-decided`, and submit the union.** Recall is weighted higher (F2), so the overlap costs little and covers both readings.
- **Fully labelled window:** decisions from 1 Oct 2025 to 31 Mar 2026. Q3/2025 is only partly labelled (summaries, no xlsx), so its negatives are *unknown*, not negative.

## 1. The selection funnel (window, n = 3,935)

| Stage | Kept | Positives | Rate |
|---|---:|---:|---:|
| All decisions | 3,935 | 59 | 1.5% |
| H1 chamber 8C/9C (social insurance) | 693 | 59 | 9% |
| H1 + subject area UV/MV or IV | 292 | 59 | 20% |
| H2 drop procedural (inadmissible, written off, single-judge) | 220 | 59 | 27% |
| – of which UV/MV substantive | 70 | 43 | **61%** |
| – of which IV substantive | 150 | 16 | **11%** |

Every other chamber (criminal, civil, public law, …) has 0 positives in 3,242 decisions. So do unemployment, supplementary-benefit, health, AHV and pension (BVG) cases.

## 2. Verdict per hypothesis

| # | Hypothesis | Verdict | Evidence |
|---|---|---|---|
| H1 | Only social-insurance chambers, only UV/MV/IV subject areas | **Confirmed (hard gate)** | 59/59 positives; also 22/23 Q3 positives |
| H2 | Procedural rulings are never picked | **Confirmed, with rare exceptions** | UV procedural 0/24, IV procedural 0/48. One Q3 exception, 8C_455/2025 ("cavete collegae", a time-limit trap) |
| H3 | Longer = more relevant | **Supported** | UV: >25k chars 6/6, 18–25k 72%, <8k 4%. Not true for IV |
| H4 | Suva as a party matters | **Weak** | 64% vs. 58% among substantive UV. Other UVG insurers count equally (slide 12: "Rechtsprechung gilt gleich") |
| H5 | Upheld appeals matter more | **Weak in UV, stronger in IV** | UV upheld 80% (n=10) vs. dismissed 61%. IV partly upheld 31% vs. dismissed 8% |
| H6 | Novelty / leading case (star, five judges, interpretation) | **Supported but rare** | Star 4/4, five judges 3/4. Statutory-interpretation vocabulary appears 0.8× per positive vs. 0.1× per negative |
| H7 | Core UV topic | **Topic alone doesn't separate**; the *kind of question* does | Negatives are mostly "Kausalzusammenhang / rechute / Berufskrankheit / IE-Schätzung" decided on medical evidence. Positives carry more income-comparison, reduction, premium/coverage and interpretation content, and more UVG norm citations (7.3 vs. 3.1) |
| H8 | IV rulings matter when the point carries over to UV | **Supported (qualitative)** | IV positives: Hilflosenentschädigung 2/2, Drittauszahlung, Invalideneinkommen/Tabellenlöhne, berufliche Massnahmen, cantonal procedure costs. Routine IV pension cases are 9% |

## 3. The theory in one paragraph
Suva's lawyers don't pick "accident cases". They pick **rulings that change or confirm how a UVG insurer must decide**.
- **Gate:** social-insurance chamber, UV/MV/IV, and a decision on the merits.
- **UV cases:** the default is "relevant" (~60%). They are dropped when the court merely *applied settled law to the medical facts of one person*: causality of specific complaints, recurrence, an IE percentage weighed on conflicting reports, mostly under arbitrariness review of the facts. Such rulings are shorter (median 13k vs. 17k chars) and cite fewer UVG norms.
- **IV cases:** the default is "not relevant" (~11%). They are picked only when they settle a **cross-branch principle** that UV shares via ATSG or parallel rules: income comparison / Tabellenlöhne, Hilflosenentschädigung, duty to mitigate damage, third-party payment, procedure.
- **Rare picks outside the gate** follow the same logic: a "lesson for practitioners" (8C_455/2025, a procedural time-limit trap), or a private-insurance ruling whose principle carries over to social insurance (4A_106/2025, a VVG daily-allowance case on the transition period for a change of occupation).

## 4. What the rules alone achieve (in-sample, window; an optimistic upper bound)

| Rule | Predicted | TP | Precision | Recall | F2 |
|---|---:|---:|---:|---:|---:|
| UV substantive only | 70 | 43 | 0.61 | 0.73 | 0.70 |
| Gate G2 (UV ∪ IV substantive) | 220 | 59 | 0.27 | 1.00 | 0.65 |
| UV substantive + IV substantive not dismissed | 103 | 50 | 0.49 | 0.85 | 0.74 |

So the gate is solved by rules. **What's left is two judgment calls an LLM is suited to make:**
1. Within UV: "legal point with reach" vs. "fact-specific application of settled law".
2. Within IV: "principle that carries over to UV" vs. "routine IV pension case".

## 5. Implications for the Phase B design
- **Stage 1:** a deterministic gate (G2) that logs each fired rule. It gives 100% recall on the window. Add a cheap rescue pass: any decision mentioning UVG/UVV/ATSG/Suva outside the gate goes to the LLM.
- **Stage 2:** Apertus answers three targeted questions per gated case, each with a one-sentence reason:
  - Is the core dispute a legal question or an assessment of evidence?
  - Does the outcome bind how a UVG insurer decides future cases?
  - For IV, does the principle carry over to UV?

  The questions are few-shot with positive/negative pairs from `hard_negatives.csv`.
- **Stage 3:** logistic scorer on [gate rules + length + UVG-norm density + interpretation markers + LLM answers]. Validate with a time split (Q4 → Q1, Q1 → Q4), then choose the F2-optimal threshold. Aim for ~45–60 predictions per quarter.
- **Explanations** come for free: the triggered Basisregeln from slide 12 plus the LLM's reason, which matches the "Begründung der Relevanz" column on slide 14.

## 6. Caveats
- n = 59 labels. The confidence intervals are wide (see `hypotheses.md`), so treat the sub-topic rates as anecdotes.
- The outcome, judge-count and party regexes are heuristic. The judge count occasionally reads 2 or 4 because of composition-block quirks.
- The Apertus-8B topic clusters (from `explore/`, local only) confirm that topic alone doesn't separate picks: 35 of 59 picks sit in cluster 11 "Accident Insurance – Causal and Disability Issues", but so do 27 non-picks (35/62). The 8B outcome labels are unreliable (they call most inadmissible rulings "dismissed"), so we use the regex outcome.
- Among substantive UV cases, the positive rate drops for rulings *published* in Feb–Mar 2026 (8/15, 5/15 vs. 11/12 in Jan). This may be labelling lag at snapshot time (latest "Erstellt" 2026-06-23) rather than lower relevance. Validate before trusting March negatives.
