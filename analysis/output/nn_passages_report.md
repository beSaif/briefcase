# Passage-level matching: 98 test rulings vs the 55 rulings Suva picked

Considerations only, split at the numbered considerations: 1130 test passages, 716 passages from the picked rulings; 360 boilerplate passages (E. 1 admissibility / standard of review, short cost passages) are embedded but not matched. "Legal" passages carry interpretation markers or substantive article references: 539 of 1486. Embeddings centred per language. Inkling: thinkingmachines/Inkling-2-Mini, middle layer (hidden state 24 of 49), 587.8 s, peak GPU 55.5 GB.

**No relevance labels exist for these 98 rulings.** The checks below are label-free; they show whether the matching spreads over the picked rulings and ignores language, not whether a ruling is relevant.

## 1. Does the matching still collapse onto hubs?

| embedding | score | different picked rulings chosen (of 55) | rulings taken by the 3 biggest hubs | biggest hubs | nearest in same language |
|---|---|---:|---:|---|---:|
| Inkling middle layer | best passage pair | 37 | 17% | 8C_241/2025 (6), 8C_450/2025 (6), 8C_185/2025 (5) | 76% |
| Inkling middle layer | best legal pair | 35 | 27% | 8C_241/2025 (10), 8C_224/2025 (9), 8C_687/2024 (7) | 76% |
| Inkling middle layer | legal pair + hub correction (CSLS) | 46 | 17% | 8C_224/2025 (7), 8C_241/2025 (6), 8C_676/2024 (4) | 71% |
| bge-m3 | best passage pair | 38 | 22% | 8C_450/2025 (9), 8C_185/2025 (7), 8C_223/2025 (6) | 94% |
| bge-m3 | best legal pair | 35 | 24% | 8C_450/2025 (11), 8C_241/2025 (7), 8C_318/2025 (6) | 92% |
| bge-m3 | legal pair + hub correction (CSLS) | 44 | 18% | 8C_450/2025 (8), 9C_65/2025 (6), 8C_241/2025 (4) | 81% |

Reference from the previous run (header + facts + operative part vs. summary text): 4–7 different summaries chosen, the 3 biggest hubs took 90–98% of the rulings.

## 2. Do the two models agree?

Same nearest picked ruling (CSLS): 47%. bge-m3's choice is among Inkling's top 5: 73%. (Previous run: 3% agreement.)

## 3. How many of the 98 sit near a picked ruling?

- **CSLS > 0** (the pair is closer than both rulings' usual neighbours): **70 of 98**.
- **Mutual nearest neighbours** (the picked ruling's best test match is this ruling too): **34 of 98**.
- Both: 33. Of those, 21 also share a substantive article with their match.
- Matches share at least one substantive article in 50 of 98 cases; the matched passage pair itself cites the same article in 37.

Language: if language played no role, about 47% of matches would be in the same language (test rulings 59% German, picked rulings 40% German). Inkling's 71% and bge-m3's 81% after centring show a remaining same-language pull.

### Strongest 12 matches

| ruling | lang | picked ruling | CSLS | passage pair | shared articles | bge-m3 agrees |
|---|---|---|---:|---|---|---|
| 8C_349/2025 | fr | 8C_7/2025 (fr) | 0.493 | E. 4.2.2 ↔ E. 4.2 | ATSG 16, IVG 28a | yes |
| 8C_689/2025 | fr | 8C_334/2025 (fr) | 0.456 | E. 3.2 ↔ E. 3.2 | – | yes |
| 8C_552/2025 | fr | 8C_351/2025 (fr) | 0.451 | E. 3 ↔ E. 3 | ATSG 52, ATSV 10, ATSV 10 1, ATSV 10 5 | yes |
| 8C_441/2025 | de | 8C_719/2024 (de) | 0.446 | E. 3 ↔ E. 2.1 | ATSG 16, UVG 18, UVG 18 1 | yes |
| 8C_340/2025 | fr | 8C_179/2025 (fr) | 0.442 | E. 2 ↔ E. 3 | UVG 19, UVG 19 1 | yes |
| 8C_137/2025 | fr | 8C_508/2025 (fr) | 0.438 | E. 5.3 ↔ E. 3 | UVG 24, UVG 24 1, UVV 36, UVV 36 2 | yes |
| 8C_419/2025 | fr | 8C_179/2025 (fr) | 0.434 | E. 2.2 ↔ E. 3 | UVG 19, UVG 19 1 | yes |
| 8C_681/2025 | fr | 8C_318/2025 (fr) | 0.408 | E. 4.4 ↔ E. 3.3 | ATSG 52, ATSG 61, ATSG 81, ATSV 10, ATSV 10 5 | yes |
| 8C_563/2025 | de | 8C_531/2025 (de) | 0.402 | E. 2.2 ↔ E. 2.2 | ATSG 61, ATSG 9, IVG 42, IVG 42 1 | yes |
| 8C_484/2025 | de | 8C_458/2025 (de) | 0.354 | E. 4.4 ↔ E. 7 | – | yes |
| 8C_580/2025 | fr | 8C_178/2025 (fr) | 0.283 | E. 4.3.2 ↔ E. 4.3.4 | – | yes |
| 8C_516/2025 | de | 8C_366/2024 (de) | 0.276 | E. 3.7 ↔ E. 3.2 | UVG 6, UVG 6 1, UVG 6 2 | yes |

### Weakest 8 matches

| ruling | lang | picked ruling | CSLS | passage pair | shared articles | bge-m3 agrees |
|---|---|---|---:|---|---|---|
| 9C_91/2026 | fr | 8C_525/2025 (fr) | -0.112 | E. 2 ↔ E. 4 | – | no |
| 9C_8/2026 | fr | 8C_135/2025 (it) | -0.135 | E. 3 ↔ E. 3 | – | no |
| 8C_470/2025 | de | 8C_458/2025 (de) | -0.208 | E. 3.2 ↔ E. 6 | UVG 1a | no |
| 9C_29/2026 | fr | 8C_180/2025 (de) | -0.209 | E. 3.3 ↔ E. 3.3 | ATSG 61 | no |
| 8C_732/2025 | fr | 8C_176/2025 (fr) | -0.214 | E. ? ↔ E. ? | – | no |
| 8C_395/2025 | de | 8C_607/2024 (fr) | -0.227 | E. 2 ↔ E. 5 | – | no |
| 9C_246/2026 | fr | 9C_65/2025 (it) | -0.239 | E. 3 ↔ E. 3.2 | ATSG 56, ATSG 56 2, IVV 74 | yes |
| 8C_453/2025 | de | 8C_224/2025 (de) | -0.259 | E. 4 ↔ E. 4.2 | – | no |

Full table with passage excerpts: `nn_passages/test_matches.csv`
