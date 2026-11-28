# Area prior + LLM tie-breaker (classify v2-p4, IV rulings only)

IV rulings graded: 150 of 150. Every UV/MV ruling is flagged without an LLM call.

## 1. Pick rate per level (is the grade meaningful?)

| level | Q4 picked / n | Q1 picked / n |
|---|---|---|
| clear_no | 1 / 10 (10%) | 2 / 11 (18%) |
| likely | 4 / 54 (7%) | 6 / 69 (9%) |
| all IV | 5 / 64 (8%) | 8 / 80 (10%) |

Levels kept (chosen on Q4): **none**.

## 2. The whole list on Q1 2026 (never used for choosing)

### 2026 Q1: 124 rulings, 31 picks

| list | F2 | precision | recall | flagged |
|---|---:|---:|---:|---:|
| rule: UV/MV on the merits + IV not dismissed | 0.771 | 0.45 | 0.94 | 64 |
| UV/MV only | 0.685 | 0.52 | 0.74 | 44 |
| everything | 0.625 | 0.25 | 1.00 | 124 |
| classify v1 on IV (UV/MV all flagged) | 0.622 | 0.26 | 0.97 | 117 |
| classify v2 on IV (UV/MV all flagged) | 0.678 | 0.45 | 0.77 | 53 |
| **v2-p4: UV/MV + IV levels ** | 0.685 | 0.52 | 0.74 | 44 |
| v2-p4 and rule: UV/MV + IV (levels  or not dismissed) | 0.771 | 0.45 | 0.94 | 64 |
| ceiling: UV/MV + IV picks only | 0.881 | 0.60 | 1.00 | 52 |

### both quarters (Q4 partly used for choosing): 220 rulings, 59 picks

| list | F2 | precision | recall | flagged |
|---|---:|---:|---:|---:|
| rule: UV/MV on the merits + IV not dismissed | 0.737 | 0.49 | 0.85 | 103 |
| UV/MV only | 0.703 | 0.61 | 0.73 | 70 |
| everything | 0.647 | 0.27 | 1.00 | 220 |
| classify v1 on IV (UV/MV all flagged) | 0.649 | 0.28 | 0.97 | 203 |
| classify v2 on IV (UV/MV all flagged) | 0.721 | 0.52 | 0.80 | 90 |
| **v2-p4: UV/MV + IV levels ** | 0.703 | 0.61 | 0.73 | 70 |
| v2-p4 and rule: UV/MV + IV (levels  or not dismissed) | 0.737 | 0.49 | 0.85 | 103 |
| ceiling: UV/MV + IV picks only | 0.916 | 0.69 | 1.00 | 86 |

