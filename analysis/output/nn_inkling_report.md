# Inkling-2-Mini vs bge-m3: 98 H2 test rulings vs Suva's 55 summaries

Rulings: header + facts + dispositive (58 German, 40 French). Summaries: 55 cases × DE + FR = 110 texts. Inkling: `thinkingmachines/Inkling-2-Mini` on HF Jobs, 49 hidden states, mid index 24, 83.8 s for all texts, peak GPU 59.8 GB. Inkling poolings: mean_last / mean_mid = mean over the text tokens of the last / middle layer; eol_last = final token after a one-line instruction in the text's language.

**No labels are used here.** The similarities show what each ruling resembles, not whether it is relevant.

## 1. Do German and French land in one space? (label-free checks)

| embedding | DE summary finds its FR translation | FR finds DE | cos to own translation | cos to other summaries | German rulings → DE / FR summaries | French rulings → DE / FR | nearest summary in ruling's language | same nearest case via DE vs FR versions |
|---|---:|---:|---:|---:|---|---|---:|---:|
| inkling:mean_last | 84% | 78% | 0.567 | 0.504 | 0.687 / 0.408 | 0.428 / 0.724 | 100% | 30% |
| inkling:mean_last (centred) | 91% | 96% | 0.626 | 0.358 | -0.639 / -0.481 | -0.543 / -0.564 | 40% | 2% |
| inkling:mean_mid | 100% | 100% | 0.994 | 0.955 | 0.939 / 0.939 | 0.940 / 0.941 | 50% | 88% |
| inkling:mean_mid (centred) | 100% | 100% | 0.897 | 0.242 | -0.483 / -0.381 | -0.456 / -0.379 | 41% | 55% |
| inkling:eol_last | 58% | 40% | 0.617 | 0.552 | 0.804 / 0.555 | 0.569 / 0.825 | 100% | 14% |
| inkling:eol_last (centred) | 98% | 93% | 0.319 | 0.027 | -0.158 / -0.049 | -0.062 / -0.176 | 79% | 30% |
| bge-m3 | 100% | 100% | 0.797 | 0.478 | 0.529 / 0.506 | 0.496 / 0.514 | 94% | 50% |
| bge-m3 (centred) | 100% | 100% | 0.639 | 0.068 | -0.193 / -0.116 | -0.148 / -0.158 | 30% | 55% |

Reading: a good multilingual embedding finds the own translation ~100% of the time, gives similar DE/FR values per row, and its nearest-summary choice does not depend on the summary's language (high consistency, nearest-in-own-language near the 50% you'd expect without a language pull).

## 1b. Hubness: do the rulings spread over the summaries, or collapse onto a few?

| embedding | distinct nearest summaries (of 55) | rulings taken by the 3 biggest hubs | biggest hubs (rulings) |
|---|---:|---:|---|
| inkling:mean_last | 4 | 98% | 8C_351/2025 (65), 8C_314/2025 (23), 8C_613/2025 (8) |
| inkling:mean_last (centred) | 7 | 90% | 8C_184/2025 (56), 8C_318/2025 (24), 8C_508/2025 (8) |
| inkling:mean_mid | 7 | 94% | 8C_368/2025 (83), 8C_351/2025 (5), 8C_62/2025 (4) |
| inkling:mean_mid (centred) | 9 | 90% | 8C_368/2025 (77), 8C_44/2025 (6), 9C_65/2025 (5) |
| inkling:eol_last | 13 | 70% | 8C_368/2025 (43), 8C_720/2024 (13), 8C_135/2025 (13) |
| inkling:eol_last (centred) | 33 | 33% | 8C_720/2024 (17), 8C_450/2025 (9), 8C_368/2025 (6) |
| bge-m3 | 8 | 89% | 8C_351/2025 (76), 8C_172/2025 (8), 8C_525/2025 (3) |
| bge-m3 (centred) | 18 | 53% | 8C_719/2024 (33), 8C_318/2025 (11), 8C_351/2025 (8) |

Reading: if most rulings share one nearest summary, the match reflects text type and boilerplate (court header vs. prose summary), not legal content, and per-case matches should not be trusted.

## 2. Nearest Suva summary per test ruling: inkling:mean_mid (best translation retrieval) vs bge-m3 (centred)

Best-match cosine, inkling:mean_mid: median 0.968 (IQR 0.965–0.972); bge-m3: median 0.115. Same nearest summary case in both models: 3%.

### Strongest 10 matches (Inkling)

| ruling | lang | area | Inkling top-3 summaries (cos) | bge-m3 nearest (cos) |
|---|---|---|---|---|
| 8C_580/2025 | fr | UV/MV | 8C_351/2025/fr (0.981), 8C_351/2025/de (0.981), 8C_368/2025/fr (0.971) | 8C_318/2025 (0.368) |
| 8C_344/2025 | fr | UV/MV | 8C_62/2025/de (0.980), 8C_62/2025/fr (0.979), 8C_172/2025/fr (0.978) | 8C_62/2025 (0.138) |
| 8C_718/2025 | fr | UV/MV | 8C_351/2025/de (0.978), 8C_351/2025/fr (0.978), 8C_318/2025/fr (0.970) | 8C_318/2025 (0.168) |
| 8C_137/2025 | fr | UV/MV | 8C_179/2025/fr (0.978), 8C_72/2025/fr (0.977), 8C_656/2024/fr (0.976) | 8C_223/2025 (0.101) |
| 8C_307/2025 | fr | UV/MV | 8C_62/2025/de (0.978), 8C_62/2025/fr (0.977), 8C_179/2025/fr (0.977) | 8C_172/2025 (0.244) |
| 9C_246/2026 | fr | IV | 8C_351/2025/de (0.976), 8C_351/2025/fr (0.975), 9C_65/2025/fr (0.971) | 8C_399/2025 (0.174) |
| 8C_654/2024 | fr | UV/MV | 8C_368/2025/de (0.975), 8C_179/2025/fr (0.975), 8C_525/2025/de (0.975) | 8C_525/2025 (0.079) |
| 8C_739/2024 | de | UV/MV | 8C_368/2025/de (0.975), 8C_368/2025/fr (0.974), 8C_179/2025/fr (0.971) | 8C_62/2025 (0.177) |
| 8C_705/2025 | de | IV | 8C_368/2025/de (0.974), 8C_368/2025/fr (0.973), 8C_351/2025/de (0.970) | 8C_7/2025 (0.077) |
| 8C_184/2026 | de | UV/MV | 8C_334/2025/fr (0.974), 8C_172/2025/de (0.973), 8C_334/2025/de (0.973) | 8C_172/2025 (0.153) |

### Weakest 10 matches (Inkling)

| ruling | lang | area | Inkling top-3 summaries (cos) | bge-m3 nearest (cos) |
|---|---|---|---|---|
| 8C_554/2025 | de | IV | 8C_368/2025/fr (0.962), 8C_368/2025/de (0.960), 9C_65/2025/fr (0.952) | 8C_719/2024 (0.256) |
| 9C_241/2025 | de | IV | 8C_368/2025/fr (0.962), 8C_368/2025/de (0.960), 9C_65/2025/fr (0.954) | 8C_719/2024 (0.199) |
| 9C_137/2025 | de | IV | 8C_368/2025/fr (0.962), 8C_368/2025/de (0.961), 8C_177/2025/fr (0.957) | 8C_145/2025 (0.032) |
| 9C_85/2025 | de | IV | 8C_368/2025/de (0.961), 8C_368/2025/fr (0.961), 9C_65/2025/fr (0.958) | 8C_719/2024 (0.112) |
| 8C_590/2025 | de | IV | 8C_368/2025/fr (0.959), 8C_368/2025/de (0.957), 8C_177/2025/fr (0.951) | 8C_719/2024 (0.095) |
| 8C_395/2025 | de | IV | 8C_368/2025/fr (0.958), 8C_368/2025/de (0.957), 8C_177/2025/fr (0.954) | 8C_314/2025 (0.023) |
| 9C_91/2026 | fr | IV | 8C_368/2025/fr (0.958), 8C_368/2025/de (0.955), 9C_65/2025/fr (0.954) | 8C_145/2025 (0.043) |
| 8C_454/2025 | fr | IV | 8C_368/2025/fr (0.958), 8C_368/2025/de (0.955), 9C_65/2025/fr (0.954) | 8C_145/2025 (-0.012) |
| 8C_208/2026 | de | IV | 8C_368/2025/fr (0.952), 8C_368/2025/de (0.950), 9C_65/2025/fr (0.949) | 8C_351/2025 (0.046) |
| 9C_111/2026 | fr | IV | 9C_65/2025/fr (0.936), 8C_368/2025/fr (0.933), 8C_368/2025/de (0.928) | 8C_145/2025 (0.188) |

Full table (all 98): `nn_inkling/test_vs_summaries.csv`
