# Overnight summary audit, Q2 2026 (pipeline `sum-v4`)

*AI-assisted development audit (Claude, 28 Nov 2026). Not product output and not a lawyer's review. Nothing was regenerated and no LLM was called.*

## Scope and method

- Input: `results/summaries.jsonl` (70 texts, all `sum-v4`, all `generated`), `results/predictions_q2_2026.csv` and the full rulings in `data/q2-2026-decided/decisions/`.
- "Relevant" means band high or medium in the predictions: 41 rulings (29 high, 12 medium).
- Deterministic checks ran on every text. They reused the product's own parsers in `src/suva/summarize/source.py` (outcome, articles, considerations, amounts, dates) and added a few independent regexes.
- The same style metrics ran on Suva's 55 human summaries (`judgements/`) as a baseline.
- All 70 texts were read against the dispositive. About 18 cases were read closely against the facts and considerations: 8C_63/2026, 8C_344, 8C_526, 8C_681, 8C_654/2024, 8C_184/2026, 8C_516, 8C_441, 8C_442, 8C_689, 8C_119, 8C_17/2026, 8C_703, 8C_580, 8C_448, 8C_739/2024, 8C_607 and 8C_256.

## 1. Coverage

- 35 of 41 relevant rulings have both a DE and an FR summary. None is empty. None ends mid-sentence. Language detection matches the label for all 70 texts.
- All 10 relevant June 2026 rulings are covered.
- 6 medium-band rulings have no summary: 8C_72/2026 (rank 31, inside the summarised top-36 window), 8C_307/2025, 8C_552/2025, 8C_213/2025, 8C_503/2024 and 8C_431/2025.
- 8C_503/2024 is marked for publication. 8C_526/2025, which *is* summarised, builds on it ("zur Publikation vorgesehen").
- Two sentences are cut off inside the text (8C_459 DE, 8C_419 DE). See the table.

## 2. Style against the house style

| Measure | Human (55) | Generated DE | Generated FR |
|---|---|---|---|
| Texts with a calendar date | 13 % | 20 % | 20 % |
| Texts with a CHF amount | 11 % | 9 % | 17 % |
| Procedure sentences per text (same regex for both) | 1.2 DE / 1.0 FR | 1.7 | 1.7 |
| Median words, rulings with considerations under 10k chars (9 cases) | target 100 / 128 | 137 | 184 |
| Median words, longer rulings (26 cases) | target 202 / 236 | 205 | 269 |
| FR words / DE words (median) | 1.19 | | 1.38 |

- My procedure regex is broader than the one behind the 0.7 figure, so compare the rows with each other, not with 0.7.
- Long rulings are on target in DE. FR runs about 14 % long.
- Short rulings run 35–45 % long in both languages. The length target in `meta.length_target` does not apply the size split.
- Length outliers (more than 1.5× or under 0.67× the target):
  - DE: 8C_739/2025 (170/100), 8C_571 (155/100), 8C_343 (132/202), 8C_689 (133/202).
  - FR: 8C_657 (455/236), 8C_66/2026 (414/236), 8C_442 (364/236), 8C_470 (359/236), 8C_526 (209/128), 8C_365 (204/128), 8C_17/2026 (193/128).
- Dates: 8C_63/2026 DE has 9 calendar dates and FR has 5. 8C_66/2026, 8C_365, 8C_17/2026 and 8C_344 have 2–3 each.
- CHF amounts: 8C_254 FR has three. 8C_441, 8C_739/2024, 8C_448, 8C_63/2026 and 8C_470 FR have one each.
- Many procedure sentences: 8C_681 (5 DE / 7 FR), 8C_703 (4 / 6), 8C_657 (4 / 6), 8C_256 DE (5), 8C_254 DE (5), 8C_419 DE (5). In 8C_681, 8C_703 and 8C_580 the procedure is the subject of the case, so those counts are fine.
- The FR text states the outcome in the facts as well as in the closing line: 8C_256, 8C_137, 8C_66/2026, 8C_739/2025, 8C_681. The checker flagged each one.
- FR ends with a stray "Décision à trois." in 8C_739/2024 and 8C_681.

## 3. FR independence

- Heuristic: same sentence count, same paragraph layout and word-count correlation per sentence pair.
- Humans: 40 of 55 pairs have the same sentence count, and the correlation is about 0.95. The human FR texts are largely translations of the DE.
- Generated: 34 of 35 pairs differ in sentence count. Only 8C_137 matches (9/9 sentences, same paragraphs, r = 0.97).
- I read 8C_137 and five other pairs. They follow the same analysis plan but are worded independently. No FR text is a sentence-by-sentence translation.
- The opposite problem is real: DE and FR sometimes disagree on facts or law (8C_516, 8C_526, 8C_63/2026, 8C_681). In 24 of 35 pairs they also cite different considerations; the checker shows this as a warning.

## 4. Grounding

- **Outcome:** all 70 texts state the outcome of the dispositive correctly (rejected, admitted, partly admitted, "soweit darauf einzutreten" / "dans la mesure où il est recevable").
- **Remand:** all 6 remand cases name the right body, including the double remand in 8C_137.
- **Appellant:** correct in all 70 texts. One misleading phrase: 8C_441 DE.
- **Articles:** 1 article cited in a summary is not in the ruling: art. 61 let. c LPGA in 8C_184/2026 FR. The checker flagged it as a problem, but the text shipped anyway.
- **Considerations:** every cited consideration number exists in the ruling.
- **Numbers:** every CHF amount, percentage and date in the summaries appears in the ruling.
- **Quotes:** every same-language quote is verbatim. Quotes in the other language are translations ("déclarations de la première heure", "numerischen Grundlagen"), so they could not be checked word for word.
- **Open problems:** 17 texts still carry open `verification.problems`.

## Problems by case

Severity: **high** = wrong holding, wrong outcome or an invented fact. **medium** = legal imprecision, a fact contradicting the ruling in a side point, or a broken sentence. **low** = style or wording. "Flagged" means the product's own `meta.checks` already point at it.

| Case | Lang | Problem | Severity | Flagged |
|---|---|---|---|---|
| 8C_344/2025 | DE+FR | Reverses consid. 6.4. The court held that the integrity pension (art. 48 MVG/LAM) *was* part of the dispute and the cantonal court "ne pouvait dès lors pas déclarer irrecevable" the claim. It only skipped a remand. DE says the cantonal court rightly found it inadmissible. FR says the Federal Court itself declares it inadmissible. | high | no |
| 8C_63/2026 | FR | "arrêt cantonal du 20 avril 2023, confirmé par le Tribunal fédéral" is invented. Consid. 4.3 says SWICA "n'a pas recouru contre l'arrêt précité". | high | no |
| 8C_63/2026 | DE | "ein Abzug für die tatsächlich ausgeübten Tätigkeiten ist erst nach diesem Stichtag zulässig" is wrong. Gains earned *within* the period up to 23 Dec 2019 are to be deducted (consid. 4.1). FR has it right. DE also gives only the 12-month period of art. 26 Abs. 2 ATSG, not the 24 months the court applies. "unterbrochen oder gekürzt versetzen" is garbled. | high | no |
| 8C_526/2025 | FR | Wrong standard of proof for a new application. FR says "vraisemblance prépondérante". Consid. 4.4 says Glaubhaftmachung, where "gewisse Anhaltspunkte genügen". DE has it right. | high | no |
| 8C_681/2025 | FR | "décision confirmée par la juridiction cantonale, qui a renvoyé la cause". The cantonal court admitted the appeal and annulled the decision (facts B.). The sentence contradicts itself and the DE. | high | no |
| 8C_654/2024 | DE | Assigns the missing pre-accident IV pension to Art. 32 Abs. 1 UVV. It belongs to Abs. 2 (consid. 5.3.3). Already in the 27 Nov audit; still present. | medium | no |
| 8C_184/2026 | FR | Cites art. 61 let. c LPGA, which is not in the ruling. DE omits the lead point of consid. 5.1: no Rückkommenstitel is needed, and the stop can be retroactive. | medium | yes (article) |
| 8C_516/2025 | FR | "exercice de la protection civile". The ruling says a company fire-brigade / breathing-apparatus drill (DE "Feuerwehrübung" is right). English "misstep" left in. | medium | no |
| 8C_441/2025 | DE | "weist die Beschwerde des Versicherten ab". The insured did not appeal. The Suva's appeal is admitted and the Einspracheentscheid confirmed. | medium | no |
| 8C_119/2025 | DE | "Teilzeitabzug fällt ausser Betracht, da keine Teilzeitbeschäftigung zumutbar ist" inverts the reason. The insured can work full time (consid. 5.2/5.3). | medium | no |
| 8C_607/2025 | FR | Defines natural causation as "cause nécessaire et adéquate", which mixes in adequacy. "l'absence d'antécédents ou d'asymptomatique" is garbled. DE first sentence is ungrammatical. | medium | no |
| 8C_344/2025 | DE | "Antizipation der Schädigung" should be the pre-existence of the condition (antériorité). "médico-pratique" is left in French. "Suvaarzt" appears in a military-insurance case. | medium | partly |
| 8C_419/2025 | DE | Broken sentence "habe vor dem eine Arthroskopie gewünscht": `drop_dates` removed the date. Facts and holding are one block. | medium | no |
| 8C_459/2025 | DE | Truncated: "Die Suva stellte die vorübergehenden Leistungen per 31." | medium | no |
| 8C_365/2025 | DE | "Unfallkausalität über den hinaus": date removed by `drop_dates`. | medium | no |
| 8C_689/2025 | DE | Opens with "Der Unfallversicherer darf davon nur abweichen". The antecedent (the court expert opinion) is missing. DE uses the French "SDRC" instead of CRPS. | medium | no |
| 8C_17/2026 | DE | "Es erinnerte daran" has no subject. Facts and holding are merged. | medium | no |
| 8C_254/2025 | DE+FR | FR has "OAA" (should be OLAA), "piastrelliste" (Italian) and "rappelle" for a first ruling. DE has "die Einspracheentscheid". | medium | partly |
| 8C_448/2025 | FR | "le Tribunal cantonal a admis l'opposition". It admitted the appeal (recours). | low | no |
| 8C_739/2024 | DE+FR | The insured died, and the appellants are the heirs (dispositive 1: "Das Verfahren wird fortgesetzt"). Neither text says so. FR has stray "Décision à trois." and English "self-study". | low | no |
| 8C_681/2025 | DE+FR | FR states the outcome twice and ends with a stray "Décision à trois.". DE has "einen 30-tägigen Nachfrist". | low | yes (outcome) |
| 8C_349/2025 | DE | "bestätigte die Verfügung der Suva": the dispositive confirms the Einspracheentscheid. "der Valideneinkommen". | low | no |
| 8C_739/2025 | DE | "Die Berichte der Suvaarzt". 170 words for a short ruling (target 100). | low | no |
| 8C_686/2025 | FR | "un glissade" (twice). | low | no |
| 8C_66/2026 | FR | Outcome in the facts. 414 words (target 236). 3 dates. | low | yes |
| 8C_63/2026 | DE | 9 calendar dates. | low | no |
| 8C_657/2025 | FR | 455 words (target 236). | low | yes |
| 8C_442, 8C_470, 8C_526, 8C_365, 8C_17/2026 | FR | Longer than 1.5× the target. | low | partly |
| 8C_256, 8C_137, 8C_739/2025 | FR | Outcome repeated in the facts. | low | yes |
| 8C_72/2026, 8C_307, 8C_552, 8C_213, 8C_503/2024, 8C_431 | – | Relevant (medium band) but no summary. 8C_503/2024 is marked for publication. | medium | – |

**Counts:** 5 high (4 cases), 14 medium on summaries plus 1 coverage gap, 12 low rows. No wrong outcome or wrong appellant, no invented numbers, no invented consideration numbers, 1 invented article.

## Fix list

1. Fix the five high items by hand in the UI: 8C_344 (DE+FR), 8C_63/2026 (DE+FR), 8C_526 FR, 8C_681 FR. None of them was flagged by the checker. Each one is a single sentence.
2. `style.drop_dates`: after removing a date, reject the edit if it leaves a dangling preposition ("vor dem", "über den hinaus", "per 31."). Re-run on 8C_419, 8C_459 and 8C_365, or restore the date.
3. Add a "sentence starts with an unresolved pronoun" check ("Es erinnerte", "davon" in the first sentence): 8C_17, 8C_689.
4. Do not ship texts with open `verification.problems` (17 texts, including the art. 61 LPGA in 8C_184 FR).
5. Add a DE/FR consistency check on key facts (activity, cantonal outcome, standard of proof). The disagreements between languages are where the errors were.
6. Apply the judgement-size length targets (under 10k chars of considerations: about 100 DE / 128 FR) in `style.length_target`. Short rulings are 35–45 % too long. FR on long rulings is about 14 % too long.
7. Remove the stray "Décision à trois." closing. Only five-judge cases or cases marked for publication get a closing line.
8. Summarise the 6 missing medium-band rulings, at least 8C_72/2026 (rank 31) and 8C_503/2024 (marked for publication).
9. Small terminology fixes: OAA → OLAA, SDRC → CRPS in DE, "Antizipation" → "Vorbestehen", "protection civile" ≠ Feuerwehr, "opposition" ≠ recours, heirs as appellants in 8C_739/2024.
