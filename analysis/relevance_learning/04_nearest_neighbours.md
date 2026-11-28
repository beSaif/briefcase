# 4. Nearest neighbours: does a ruling resemble what Suva picked before?

The idea: Suva's earlier picks, and its 55 summaries of them, are examples of "relevant". A new ruling close to them should be relevant too. We tried this at four levels: whole ruling, header+facts+dispositive, passages, and cards.

## 4.1 Whole-ruling kNN with bge-m3 (labelled train, time-honest)
- **Setup:** views were the court's own dispute statement and/or chunks of the considerations. Anchors were earlier labelled rulings, Suva's summaries, or both.
- **Language:** German and French texts sat apart (same-language cosine 0.67 vs. 0.59). **Centring per language** removed that offset.
- **Result:** the best version reached F2 0.70 on Q1, below the rule's 0.771. Within-UV AUC stayed between 0.39 and 0.61 depending on the view, and flipped between directions.

## 4.2 Inkling-2-Mini vs. bge-m3 (98 Q2 rulings vs. 55 summaries, no labels)
- **Run:** `thinkingmachines/Inkling-2-Mini` on HF Jobs (one RTX Pro 6000, 84 s for 208 texts), with three poolings: last-layer mean, middle-layer mean, and last token after an instruction.
- **Language checks:**
  - The **middle layer** is language-neutral: a German summary finds its French translation 100% of the time.
  - The **last layer** is language-bound: 100% of nearest neighbours were in the ruling's own language.
- **Hubness:** the matching collapsed onto a few summaries. Without centring, the 3 biggest hubs took 70–98% of all 98 rulings, so the match reflected text type (court ruling vs. prose summary), not legal content.

## 4.3 Passage-level matching (the fix for hubness)
- **Setup:**
  - Compare considerations passage by passage, not whole texts.
  - Skip boilerplate (E. 1 admissibility, cost passages).
  - Prefer "legal" passages: interpretation markers or substantive articles, with FR/IT law names mapped to German (LAA→UVG, LPGA→ATSG).
  - Correct for hubs with **CSLS** (k = 5).
- **Hubs:** 44–46 of 55 picked rulings were chosen (not 4–7), and the 3 biggest hubs took 17–18% (not 90%+).
- **Agreement:** bge-m3 and Inkling agreed on the nearest pick 47% of the time (it was 3% before).
- **Near matches:** 70 of 98 test rulings had CSLS > 0, and 34 were mutual nearest neighbours.
- **Time-honest on train** (`nn/train_match.py`): CSLS to picks averaged 0.133 for picks vs. 0.092 for non-picks (Q1). **As a score it added almost nothing:** within-UV AUC 0.50 → 0.52.

## 4.4 Card-level matching
- **Setup:** embed each ruling's legal-point card (legal question + rule stated + concepts + provisions) and compare it with labelled cards decided earlier.
- **Features:** closest pick, closest non-pick, the margin between them, and the pick share among the 7 nearest cards.

| on Q1 (fitted on Q4) | AUC within UV |
|---|---:|
| rules only | 0.50 |
| rules + card NN | **0.42** |
| rules + card fields | 0.71 |
| rules + card fields + card NN | 0.62 |

## Why similarity doesn't predict picks
Being close to a picked ruling mixes two opposite cases:
- **same topic, new point:** picked
- **same topic, nothing new, just a repeat of a known rule:** skipped

Suva collects the first kind, and similarity can't tell the two apart. The two effects cancel out at every level we tried.

**What matching is good for: evidence.** It finds the right comparable ruling and the matching paragraphs, which is exactly what the grounded judge needs (→ 05). In the final flow it's the judge's input, not a score feature.

Sources: `analysis/nn/` (`nn_embed.py`, `nn_eval.py`, `inkling_*.py`, `passages*.py`, `train_match.py`), `analysis/kb/card_nn.py`, and the reports `analysis/output/nn_report.md`, `nn_inkling_report.md`, `nn_passages_report.md`.
