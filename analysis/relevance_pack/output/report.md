# Relevance pack: result

## 1. Time-honest check on the labelled quarters (fit on one, test on the other)

| fit → test | version | AUC | AUC within UV | AUC within IV | F2 | recall | picks in top 30 |
|---|---|---:|---:|---:|---:|---:|---:|
| 2025 Q4 → 2026 Q1 | fixed rule (list only) | – | – | – | 0.771 | 0.94 | – |
| 2025 Q4 → 2026 Q1 | rules only | 0.703 | 0.500 | 0.222 | 0.685 | 0.74 | 17 of 31 |
| 2025 Q4 → 2026 Q1 | rules + judge | 0.782 | 0.614 | 0.526 | 0.691 | 0.81 | 15 of 31 |
| 2025 Q4 → 2026 Q1 | rules + cards | 0.762 | 0.709 | 0.342 | 0.685 | 0.74 | 20 of 31 |
| 2025 Q4 → 2026 Q1 | rules + cards + judge | 0.785 | 0.726 | 0.469 | 0.663 | 0.77 | 19 of 31 |
| 2026 Q1 → 2025 Q4 | fixed rule (list only) | – | – | – | 0.695 | 0.75 | – |
| 2026 Q1 → 2025 Q4 | rules only | 0.804 | 0.500 | 0.466 | 0.695 | 0.75 | 20 of 28 |
| 2026 Q1 → 2025 Q4 | rules + judge | 0.846 | 0.567 | 0.610 | 0.755 | 0.86 | 20 of 28 |
| 2026 Q1 → 2025 Q4 | rules + cards | 0.829 | 0.717 | 0.527 | 0.695 | 0.75 | 20 of 28 |
| 2026 Q1 → 2025 Q4 | rules + cards + judge | 0.845 | 0.750 | 0.582 | 0.755 | 0.86 | 20 of 28 |

## 2. Final model (fitted on all 220 labelled rulings, 59 picks)

Weights (standardised): `is_uv` +1.21, `v_applied` -0.51, `iv_not_dismissed` +0.34, `card_rule_work` +0.33, `card_full_review` +0.32, `v_different_issue` -0.22, `own_legal_point` -0.15, `v_new_aspect` +0.08, `card_fact_only` +0.02, `card_insured_wins` +0.01, `v_departure` -0.01

Cut-off 0.367 (median over 20 repeated 5-fold CVs): cross-validated F2 of the list (rule ∪ score ≥ cut-off) on the 220 = 0.746.

## 3. Q2/2026: 62 of 98 rulings flagged relevant

Rule flags 59, score flags 51, added by the score only 3. UV/MV flagged 30 of 30, IV flagged 32 of 68.

Judge verdicts: applied 82, new_aspect 9, departure 5, unparsed 1, different_issue 1

| # | case | area | score | verdict | court action | why higher | closest Suva pick | legal question |
|---:|---|---|---:|---|---|---|---|---|
| 1 | 8C_419/2025 | UV/MV | 0.97 | new_aspect | refine | court refines/interprets a rule; full legal review | 8C_179/2025 | L'assureur-accidents peut-il mettre fin aux prestations de soins et aux indemnités journalières lorsque l'état |
| 2 | 8C_137/2025 | UV/MV | 0.97 | departure | refine | court refines/interprets a rule; full legal review | 8C_508/2025 | Dans le cadre d'un concours de prestations entre une rente d'invalidité et une rente complémentaire de l'assur |
| 3 | 8C_184/2026 | UV/MV | 0.93 | new_aspect | refine | court refines/interprets a rule | 8C_143/2024 | Ob die Unfallversicherung ihre Leistungen für die Folgen eines Misstritts, bei dem ein Sehnenriss operativ beh |
| 4 | 8C_654/2024 | UV/MV | 0.91 | applied | refine | court refines/interprets a rule; full legal review | 8C_399/2025 | La part de la rente de l'assurance-invalidité couvrant des atteintes à la santé d'origine maladive doit-elle ê |
| 5 | 8C_441/2025 | UV/MV | 0.91 | applied | refine | court refines/interprets a rule; full legal review | 8C_719/2024 | Wie ist das Valideneinkommen einer versicherten Person zu bestimmen, wenn sie im Unfallzeitpunkt in gekündigte |
| 6 | 8C_516/2025 | UV/MV | 0.91 | applied | refine | court refines/interprets a rule; full legal review | 8C_366/2024 | Ist das Ereignis vom 31. August 2023 ein Unfall im Sinne von Art. 4 ATSG und besteht eine Leistungspflicht der |
| 7 | 8C_119/2025 | UV/MV | 0.91 | applied | refine | court refines/interprets a rule; full legal review | 8C_656/2024 | Ob bei der Bemessung des Invalideneinkommens nach Art. 16 ATSG ein Abzug vom Tabellenlohn zu gewähren ist, wen |
| 8 | 9C_85/2025 | IV | 0.88 | new_aspect | refine | court refines/interprets a rule; full legal review | 9C_65/2025 | Ob die Auferlegung von Gerichtskosten und die Kürzung einer Parteientschädigung an eine obsiegende Partei im k |
| 9 | 8C_444/2025 | IV | 0.88 | new_aspect | refine | court refines/interprets a rule; full legal review | 8C_185/2025 | Ist das standardisierte Abklärungsinstrument FAKT2 auch bei einem massiv überdurchschnittlichen Aufwand für Er |
| 10 | 8C_349/2025 | UV/MV | 0.88 | applied | refine | court refines/interprets a rule; full legal review | 8C_7/2025 | Le revenu sans invalidité doit-il être déterminé sur la base du salaire horaire de la classe de salaire A de l |
| 11 | 8C_739/2024 | UV/MV | 0.88 | applied | refine | court refines/interprets a rule; full legal review | 8C_162/2025 | Wie ist der versicherte Verdienst für die Bemessung der Invalidenrente zu bestimmen, wenn der Rentenbeginn meh |
| 12 | 8C_672/2025 | IV | 0.85 | departure | refine | court refines/interprets a rule; full legal review | 9C_65/2025 | La question de savoir si un recours déposé par voie électronique devant le Tribunal administratif fédéral dans |
| 13 | 8C_213/2025 | UV/MV | 0.85 | applied | apply_to_facts | full legal review | 8C_656/2024 | Ob die beim Beschwerdeführer festgestellten Schulterverletzungen als unfallähnliche Körperschädigung im Sinne  |
| 14 | 8C_256/2025 | UV/MV | 0.84 | applied | nan | full legal review | 8C_72/2025 | L'existence d'un lien de causalité naturelle et adéquate entre les troubles psychiques de l'assuré et l'accide |
| 15 | 8C_689/2025 | UV/MV | 0.79 | applied | confirm_disputed | full legal review | 8C_334/2025 | L'assuré a-t-il droit à une rente d'invalidité de 100 % et à une indemnité pour atteinte à l'intégrité de 27.5 |
| 16 | 8C_340/2025 | UV/MV | 0.78 | applied | refine | court refines/interprets a rule | 8C_179/2025 | L'indemnité pour atteinte à l'intégrité doit-elle être calculée en tenant compte de l'appareillage auditif et  |
| 17 | 8C_552/2025 | UV/MV | 0.78 | applied | refine | court refines/interprets a rule | 8C_351/2025 | L'assureur-accidents peut-il déclarer irrecevable une opposition insuffisamment motivée lorsque l'assuré, repr |
| 18 | 8C_307/2025 | UV/MV | 0.78 | applied | refine | court refines/interprets a rule | 8C_62/2025 | Une demande de prise en charge de séquelles ou de rechute tardive après une décision sur opposition entrée en  |
| 19 | 8C_580/2025 | UV/MV | 0.78 | applied | refine | court refines/interprets a rule | 8C_67/2025 | Une demande de procuration écrite requise par l'assureur-accidents pour que l'opposition soit recevable doit-e |
| 20 | 8C_27/2026 | UV/MV | 0.78 | applied | refine | court refines/interprets a rule | 8C_607/2024 | L'état de santé de l'assuré était-il stabilisé au 30 novembre 2023, ce qui justifiait la fin du versement de l |
| 21 | 8C_686/2025 | UV/MV | 0.78 | applied | refine | court refines/interprets a rule | 8C_477/2024 | Ist das Ereignis vom 6. Mai 2024 als Unfall im Sinne von Art. 4 ATSG zu qualifizieren, wenn die Beschwerdegegn |
| 22 | 8C_703/2025 | UV/MV | 0.78 | applied | refine | court refines/interprets a rule | 8C_231/2025 | Ist eine Einsprache gegen eine Verfügung der Unfallversicherung rechtsgenüglich begründet, wenn sie lediglich  |
| 23 | 8C_442/2025 | UV/MV | 0.78 | applied | refine | court refines/interprets a rule | 8C_78/2025 | Besteht ein Anspruch auf eine Integritätsentschädigung der Unfallversicherung aufgrund der aktuellen und progn |
| 24 | 8C_3/2026 | IV | 0.73 | new_aspect | refine | court refines/interprets a rule | 8C_234/2025 | Ob die Vorinstanz bei der Invaliditätsbemessung das Valideneinkommen korrekt ermittelte und ob das Invalidenei |
| 25 | 8C_718/2025 | UV/MV | 0.73 | applied | refine | court refines/interprets a rule | 8C_455/2025 | Un renseignement erroné donné par l'autorité de recours sur la possibilité de déposer un recours par voie élec |
| 26 | 8C_727/2024 | IV | 0.73 | departure | refine | court refines/interprets a rule | 9C_145/2025 | Ist die versicherte Person im Gesundheitsfall als vollzeitlich oder teilzeitlich erwerbstätig zu qualifizieren |
| 27 | 8C_681/2025 | UV/MV | 0.72 | applied | refine | court refines/interprets a rule | 8C_318/2025 | Une opposition à une décision de l'assurance-accidents doit-elle être déclarée irrecevable si elle ne contient |
| 28 | 8C_657/2025 | UV/MV | 0.72 | applied | refine | court refines/interprets a rule | 8C_62/2025 | L'autorité cantonale de recours peut-elle renvoyer la cause à l'assureur-accidents pour qu'il mette en œuvre u |
| 29 | 9C_597/2025 | IV | 0.67 | applied | refine | court refines/interprets a rule; full legal review | 8C_687/2024 | Kann die IV-Stelle eine formell rechtskräftige Rentenverfügung aufheben, wenn die Voraussetzungen für eine pro |
| 30 | 8C_484/2025 | IV | 0.66 | departure | refine | court refines/interprets a rule | 8C_61/2025 | Ist die Nachzahlung von Kinderrenten für den Zeitraum des gemeinsamen Haushaltes der Eltern an den nicht rente |
