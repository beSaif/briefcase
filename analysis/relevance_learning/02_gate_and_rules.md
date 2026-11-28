# 2. The rule gate: which rulings can be relevant at all

## Funnel (labelled window, 3,935 rulings)

| stage | kept | Suva picks | pick rate |
|---|---:|---:|---:|
| all decisions | 3,935 | 59 | 1.5% |
| H1: chamber 8C/9C (social insurance) | 693 | 59 | 9% |
| H1 + subject area UV/MV or IV | 292 | 59 | 20% |
| H2: not procedural (inadmissible, written off, single judge) | 220 | 59 | 27% |
| of which UV/MV | 70 | 43 | **61%** |
| of which IV | 150 | 16 | **11%** |

Every other chamber (criminal, civil, public law…) has 0 picks in 3,242 decisions, and so do unemployment, supplementary-benefit, health, AHV and BVG cases.

**For Q2/2026:** 2,096 → H1 392 → +subject 146 → H2 **98** (30 UV/MV, 68 IV).

## Hypotheses checked on the gated rulings

| hypothesis | verdict | evidence |
|---|---|---|
| Only social-insurance chambers and UV/MV/IV | **confirmed (hard gate)** | 59/59 picks, and 22/23 Q3 summary picks |
| Procedural rulings are not picked | **confirmed, rare exceptions** | UV 0/24, IV 0/48. Exception: 8C_455/2025, a time-limit trap ("lesson for practice") |
| Longer = more relevant | **supported in UV** | UV > 25k chars 6/6, < 8k 4%. Not true in IV |
| Suva as a party | **weak** | 64% vs. 58% within UV. The overall 64% vs. 18% is the area effect, since Suva is never a party in IV |
| Upheld appeals matter more | **weak in UV, stronger in IV** | IV partly upheld 31% vs. dismissed 8% |
| Novelty markers (star, five judges, interpretation vocabulary) | **supported but rare** | star 4/4, five judges 3/4 |
| Topic | **topic alone doesn't separate** | negatives are mostly causality / recurrence / impairment percentage decided on medical evidence |

## What the rules achieve
**The fixed rule** "all UV/MV + IV not dismissed" scores:
- F2 **0.771** on Q1 (recall 0.94, 64 flagged)
- F2 **0.695** on Q4
- F2 0.737 on both quarters together

It's the baseline every later method is measured against.

**The rule's IV part isn't stable.** "IV not dismissed" has within-IV AUC 0.78 in Q1 but 0.50 in Q4.

**What's left for AI is two judgment calls inside the gate:**
1. **UV:** a legal point with reach vs. settled law applied to one person's medical facts.
2. **IV:** a principle that carries over to accident insurance vs. a routine IV pension case.

Sources: `analysis/output/theory.md`, `analysis/output/hypotheses.md`, `analysis/funnel.py`, `analysis/relevant/q2-2026-decided/funnel.csv`.
