# Nearest-neighbour hypothesis: does a ruling look like what Suva picked before?

Model: BAAI/bge-m3 (multilingual DE/FR/IT, run locally on mps). k = 5. Gated train: 220 cases, 59 picks (Q4/25: 28, Q1/26: 31).

## Language bias (mean cosine between train cases)

| view | centred | same language | different language |
|---|---|---:|---:|
| issue | no | 0.673 | 0.594 |
| chunks | no | 0.792 | 0.724 |
| issue | yes | 0.022 | 0.019 |
| chunks | yes | 0.031 | 0.029 |

## Results

Rules baseline (UV on the merits + IV not dismissed): Q1/26 F2 0.771 (P 0.45, R 0.94); Q4/25 F2 0.695. AUC 0.5 = coin flip.

| view | centred | anchors | Q4→Q1 AUC | AUC UV | AUC IV | F2 (P/R, yes) | Q1→Q4 AUC | AUC UV | AUC IV | F2 |
|---|---|---|---:|---:|---:|---|---:|---:|---:|---:|
| issue | no | labelled | 0.677 | 0.588 | 0.391 | 0.560 (0.23/0.87, 117) | 0.678 | 0.425 | 0.294 | 0.585 |
| issue | no | summary | 0.469 | 0.455 | 0.231 | 0.628 (0.25/1.00, 123) | 0.593 | 0.592 | 0.440 | 0.610 |
| issue | no | both | 0.676 | 0.567 | 0.399 | 0.558 (0.23/0.87, 118) | 0.687 | 0.442 | 0.294 | 0.585 |
| chunks | no | labelled | 0.703 | 0.468 | 0.526 | 0.607 (0.30/0.81, 82) | 0.764 | 0.442 | 0.496 | 0.687 |
| chunks | no | summary | 0.477 | 0.474 | 0.257 | 0.615 (0.34/0.77, 71) | 0.607 | 0.542 | 0.597 | 0.644 |
| chunks | no | both | 0.705 | 0.478 | 0.526 | 0.607 (0.30/0.81, 82) | 0.764 | 0.442 | 0.496 | 0.687 |
| issue+chunks | no | labelled | 0.699 | 0.501 | 0.443 | 0.604 (0.25/0.94, 116) | 0.713 | 0.533 | 0.286 | 0.605 |
| issue+chunks | no | summary | 0.489 | 0.466 | 0.201 | 0.585 (0.30/0.77, 81) | 0.651 | 0.608 | 0.530 | 0.616 |
| issue+chunks | no | both | 0.698 | 0.503 | 0.441 | 0.604 (0.25/0.94, 116) | 0.713 | 0.533 | 0.286 | 0.605 |
| issue | yes | labelled | 0.697 | 0.565 | 0.451 | 0.556 (0.23/0.87, 119) | 0.681 | 0.392 | 0.341 | 0.599 |
| issue | yes | summary | 0.616 | 0.433 | 0.455 | 0.625 (0.29/0.87, 92) | 0.702 | 0.475 | 0.569 | 0.730 |
| issue | yes | both | 0.686 | 0.513 | 0.464 | 0.556 (0.23/0.87, 119) | 0.716 | 0.417 | 0.343 | 0.625 |
| chunks | yes | labelled | 0.738 | 0.509 | 0.604 | 0.637 (0.31/0.87, 88) | 0.699 | 0.392 | 0.474 | 0.690 |
| chunks | yes | summary | 0.637 | 0.491 | 0.569 | 0.704 (0.37/0.90, 75) | 0.707 | 0.683 | 0.544 | 0.628 |
| chunks | yes | both | 0.737 | 0.555 | 0.604 | 0.625 (0.29/0.87, 92) | 0.715 | 0.417 | 0.482 | 0.690 |
| issue+chunks | yes | labelled | 0.729 | 0.547 | 0.533 | 0.606 (0.26/0.90, 107) | 0.665 | 0.358 | 0.288 | 0.628 |
| issue+chunks | yes | summary | 0.638 | 0.474 | 0.524 | 0.647 (0.34/0.84, 77) | 0.712 | 0.558 | 0.569 | 0.711 |
| issue+chunks | yes | both | 0.732 | 0.563 | 0.533 | 0.582 (0.25/0.87, 108) | 0.690 | 0.367 | 0.286 | 0.628 |

Best variant on Q4→Q1 (mean of within-area AUCs): **chunks, centred=True, anchors=both**.

## Test set (q2-2026-decided, 98 H2 cases): chunks, centred=True, anchors=both

Thresholds (chosen on all 220 train cases, leave-one-out): UV/MV ≥ -0.1216, IV ≥ -0.0599. Predicted relevant: 47 (UV/MV 28, IV 19).
Ranked list with nearest pick / non-pick per case: `nn/test_q2-2026-decided_ranked.csv`

Top 15:

| case | area | lang | score | relevant | nearest pick (sim) | nearest non-pick (sim) |
|---|---|---|---:|---|---|---|
| 8C_681/2025 | UV/MV | fr | 0.281 | yes | 8C_351/2025 (0.793) | 8C_186/2025 (0.389) |
| 8C_552/2025 | UV/MV | fr | 0.266 | yes | 8C_318/2025 (0.68) | 8C_186/2025 (0.334) |
| 8C_256/2025 | UV/MV | fr | 0.171 | yes | 8C_311/2025 (0.585) | 8C_397/2025 (0.357) |
| 8C_516/2025 | UV/MV | de | 0.139 | yes | 8C_477/2024 (0.533) | 8C_56/2025 (0.389) |
| 8C_739/2024 | UV/MV | de | 0.125 | yes | 8C_687/2024 (0.391) | 8C_104/2025 (0.241) |
| 8C_448/2025 | UV/MV | de | 0.110 | yes | 8C_458/2025 (0.417) | 8C_555/2025 (0.333) |
| 8C_441/2025 | UV/MV | de | 0.083 | yes | 8C_719/2024 (0.638) | 8C_246/2025 (0.594) |
| 8C_689/2025 | UV/MV | fr | 0.079 | yes | 8C_607/2024 (0.384) | 8C_221/2025 (0.311) |
| 8C_10/2026 | IV | de | 0.070 | yes | 9C_699/2024 (0.63) | 8C_501/2025 (0.602) |
| 8C_554/2025 | IV | de | 0.060 | yes | 8C_719/2024 (0.621) | 8C_320/2025 (0.506) |
| 8C_349/2025 | UV/MV | fr | 0.055 | yes | 8C_7/2025 (0.602) | 9C_629/2024 (0.519) |
| 8C_459/2025 | UV/MV | de | 0.054 | yes | 8C_656/2024 (0.467) | 8C_40/2025 (0.288) |
| 8C_184/2026 | UV/MV | de | 0.041 | yes | 8C_78/2025 (0.361) | 8C_361/2025 (0.335) |
| 9C_246/2026 | IV | fr | 0.037 | yes | 9C_65/2025 (0.395) | 8C_564/2025 (0.367) |
| 8C_419/2025 | UV/MV | fr | 0.035 | yes | 8C_179/2025 (0.52) | 8C_382/2025 (0.427) |
