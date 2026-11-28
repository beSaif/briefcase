# Knowledge approach: legal-point cards + mined yes/no operators

20 operators mined from 2025 Q4 only. Train: 220 rulings (96 Q4, 124 Q1). Operators fully answered for 220 of 220.

## A. Each operator on its own (AUC of P(yes) within an area; 0.5 = no signal, <0.5 = 'yes' means fewer picks)

| operator | meaning | dir | UV Q4 | UV Q1 | IV Q4 | IV Q1 | stable in |
|---|---|---|---:|---:|---:|---:|---|
| `q01_general_rule` | Does the court apply only established jurisprudence to the medical facts of an individual case? | against | 0.26 | 0.51 | 0.63 | 0.43 | – |
| `q02_verification_level` | Does the court examine the facts only for arbitrariness or obvious inaccuracy? | against | 0.27 | 0.51 | 0.51 | 0.53 | – |
| `q03_atsg_principle` | Is the decisive point based on a principle that also applies in accident insurance under the ATSG or equivalent rules? | for | 0.64 | 0.48 | 0.46 | 0.29 | – |
| `q04_practice_guidance` | Does the judgment contain a lesson for practice (e.g., a procedural or deadline trap) that applies beyond the case? | for | 0.82 | 0.52 | 0.64 | 0.57 | IV |
| `q05_general_statement` | Does the court formulate a general legal rule in its own words? | for | 0.74 | 0.60 | 0.67 | 0.51 | UV/MV |
| `q06_unfallqualifikation` | Does the question concern the qualification of an event as an accident within the meaning of Art. 4 ATSG (e.g., tripping, slipping, bumping)? | for | 0.50 | 0.42 | 0.53 | 0.48 | – |
| `q07_adquanz_pruefung` | Does the question concern an adäquanz test for psychological complaints following an accident classified as medium severity in the narrow sense? | for | 0.35 | 0.59 | 0.36 | 0.50 | – |
| `q08_abgrenzung_unfallaequivalente` | Does the question concern the distinction of an unnatural bodily injury under Art. 6 Abs. 2 UVG (e.g., ACL reconstruction rupture as a ligament injury)? | for | 0.50 | 0.48 | 0.62 | 0.43 | – |
| `q09_invalideneinkommen` | Does the question concern the determination of the invalid income (e.g., calculation, social wage, actual performance)? | for | 0.60 | 0.49 | 0.56 | 0.44 | – |
| `q10_valideneinkommen` | Does the question concern the determination of the valid income (e.g., based on last earned salary or hypothetical activities)? | for | 0.64 | 0.56 | 0.50 | 0.35 | UV/MV |
| `q11_verwertbarkeit_restarbeitsfaehigkeit` | Does the question concern the admissibility of utilizing the medically-theoretical residual capacity on the balanced labor market? | for | 0.65 | 0.46 | 0.60 | 0.31 | – |
| `q12_revision_rente` | Does the question concern the revisionary adjustment (reduction or cancellation) of an ongoing invalidity pension? | for | 0.33 | 0.56 | 0.49 | 0.41 | – |
| `q13_kosten_privatgutachten` | Does the question concern the reimbursement of costs for a private expert opinion when the insurer violated its duty to investigate? | for | 0.40 | 0.51 | 0.48 | 0.53 | – |
| `q14_ergaenzende_abklaerung` | Does the question concern the necessity of supplementary medical investigation under Art. 44 ATSG due to insufficient justification of the insurer's report? | for | 0.53 | 0.49 | 0.46 | 0.69 | – |
| `q15_zulassung_drittauszahlung` | Does the question concern the admissibility of third-party payment of benefits to a person entitled to maintenance? | for | 0.50 | 0.50 | 0.56 | 0.49 | – |
| `q16_bemessung_vorzustand` | Does the question concern the assessment of the compensation for impairment in the presence of pre-existing conditions, particularly if deterioration was not foreseeable at the time of fixing? | against | 0.30 | 0.44 | 0.59 | 0.32 | UV/MV |
| `q17_einstellung_natuerliche_kausalitaet` | Does the question concern the termination of benefits solely due to lack of natural causation (status quo sine vel ante)? | against | 0.28 | 0.42 | 0.40 | 0.60 | UV/MV |
| `q18_valideneinkommen_hypothetisch` | Does the question concern the determination of the valid income based on hypothetical activities rather than the last earned salary? | against | 0.62 | 0.52 | 0.54 | 0.42 | – |
| `q19_soziallohn` | Does the question concern the admissibility of actual earned income as invalid income if it corresponds to the performance and no social wage is present? | for | 0.62 | 0.61 | 0.65 | 0.52 | UV/MV |
| `q20_verfahrensrechtliche_frist` | Does the question concern procedural aspects such as deadline observance for electronic submissions or the necessity of a receipt? | against | 0.47 | 0.49 | 0.46 | 0.44 | – |

Stable operators: 6 of 20.

## B. Time-honest test: fitted on Q4, evaluated on Q1

| version | AUC | AUC within UV | AUC within IV | F2 at Q4 cut-off | recall | flagged | picks in top 30 |
|---|---:|---:|---:|---:|---:|---:|---:|
| rules only | 0.703 | 0.500 | 0.222 | 0.685 | 0.74 | 44 | 17 of 31 |
| rules + judge v1 | 0.782 | 0.614 | 0.526 | 0.691 | 0.81 | 57 | 15 of 31 |
| rules + card fields | 0.762 | 0.709 | 0.342 | 0.685 | 0.74 | 44 | 20 of 31 |
| rules + card fields + judge v1 | 0.785 | 0.726 | 0.469 | 0.659 | 0.77 | 58 | 19 of 31 |
| rules + card NN | 0.695 | 0.420 | 0.253 | 0.640 | 0.68 | 40 | 15 of 31 |
| rules + card fields + card NN | 0.730 | 0.623 | 0.260 | 0.604 | 0.81 | 83 | 18 of 31 |
| rules + card fields + card NN + judge v1 | 0.747 | 0.698 | 0.413 | 0.646 | 0.74 | 54 | 17 of 31 |
| rules + card fields + card NN + judge v1 + passage NN | 0.741 | 0.683 | 0.411 | 0.607 | 0.68 | 49 | 16 of 31 |
| rules + card fields + operators (L1) | 0.729 | 0.652 | 0.486 | 0.642 | 0.74 | 55 | 18 of 31 |
| rules + operators (L1) | 0.719 | 0.569 | 0.509 | 0.635 | 0.74 | 57 | 14 of 31 |
| rules + judge v1 + operators (L1) | 0.738 | 0.607 | 0.576 | 0.638 | 0.77 | 64 | 15 of 31 |

Fixed rule (UV/MV + IV not dismissed) on Q1: F2 **0.771** (recall 0.94, 64 flagged).

Operators the Q4 model kept (non-zero L1 weight, standardised):

- `is_uv` +1.53
- `q19_soziallohn` +0.38
- `q17_einstellung_natuerliche_kausalitaet` -0.29
- `q11_verwertbarkeit_restarbeitsfaehigkeit` +0.25
- `q15_zulassung_drittauszahlung` +0.24
- `q13_kosten_privatgutachten` -0.21
- `q16_bemessung_vorzustand` -0.21
- `q05_general_statement` +0.13
- `q07_adquanz_pruefung` -0.01

## C. Q2/2026: 98 rulings scored with rules + card fields (fitted on all 220)

Weights (standardised): `is_uv` +1.09, `card_full_review` +0.37, `card_rule_work` +0.33, `iv_not_dismissed` +0.29, `card_insured_wins` +0.10, `card_fact_only` +0.01

Rule flags 59 of 98; cards missing for 3. Top 15 by score:

| case | area | score | court action | why higher | legal question |
|---|---|---:|---|---|---|
| 8C_137/2025 | UV/MV | 0.94 | refine | court refines/interprets a rule; full legal review; insured person wins (fully or partly) | Dans le cadre d'un concours de prestations entre une rente d'invalidité et une rente complémentaire de l'assurance-accidents, comment doit-o |
| 8C_739/2024 | UV/MV | 0.92 | refine | court refines/interprets a rule; full legal review | Wie ist der versicherte Verdienst für die Bemessung der Invalidenrente zu bestimmen, wenn der Rentenbeginn mehr als fünf Jahre nach dem Unfa |
| 8C_119/2025 | UV/MV | 0.92 | refine | court refines/interprets a rule; full legal review | Ob bei der Bemessung des Invalideneinkommens nach Art. 16 ATSG ein Abzug vom Tabellenlohn zu gewähren ist, wenn die versicherte Person nach  |
| 8C_516/2025 | UV/MV | 0.92 | refine | court refines/interprets a rule; full legal review | Ist das Ereignis vom 31. August 2023 ein Unfall im Sinne von Art. 4 ATSG und besteht eine Leistungspflicht der Suva gestützt auf Art. 6 Abs. |
| 8C_349/2025 | UV/MV | 0.92 | refine | court refines/interprets a rule; full legal review | Le revenu sans invalidité doit-il être déterminé sur la base du salaire horaire de la classe de salaire A de la convention nationale du sect |
| 8C_441/2025 | UV/MV | 0.92 | refine | court refines/interprets a rule; full legal review | Wie ist das Valideneinkommen einer versicherten Person zu bestimmen, wenn sie im Unfallzeitpunkt in gekündigter Stellung war und als Gesunde |
| 8C_419/2025 | UV/MV | 0.92 | refine | court refines/interprets a rule; full legal review | L'assureur-accidents peut-il mettre fin aux prestations de soins et aux indemnités journalières lorsque l'état de santé de l'assuré est stab |
| 8C_654/2024 | UV/MV | 0.92 | refine | court refines/interprets a rule; full legal review | La part de la rente de l'assurance-invalidité couvrant des atteintes à la santé d'origine maladive doit-elle être exclue du calcul de la sur |
| 8C_689/2025 | UV/MV | 0.88 | confirm_disputed | full legal review; insured person wins (fully or partly) | L'assuré a-t-il droit à une rente d'invalidité de 100 % et à une indemnité pour atteinte à l'intégrité de 27.5 % en raison d'un syndrome dou |
| 8C_256/2025 | UV/MV | 0.88 | nan | full legal review; insured person wins (fully or partly) | L'existence d'un lien de causalité naturelle et adéquate entre les troubles psychiques de l'assuré et l'accident du 13 juillet 2018 doit-ell |
| 8C_213/2025 | UV/MV | 0.86 | apply_to_facts | full legal review | Ob die beim Beschwerdeführer festgestellten Schulterverletzungen als unfallähnliche Körperschädigung im Sinne von Art. 6 Abs. 2 lit. f UVG z |
| 8C_184/2026 | UV/MV | 0.82 | refine | court refines/interprets a rule; insured person wins (fully or partly) | Ob die Unfallversicherung ihre Leistungen für die Folgen eines Misstritts, bei dem ein Sehnenriss operativ behandelt wurde, rückwirkend per  |
| 8C_340/2025 | UV/MV | 0.82 | refine | court refines/interprets a rule; insured person wins (fully or partly) | L'indemnité pour atteinte à l'intégrité doit-elle être calculée en tenant compte de l'appareillage auditif et des troubles bilatéraux, et l' |
| 8C_718/2025 | UV/MV | 0.82 | refine | court refines/interprets a rule; insured person wins (fully or partly) | Un renseignement erroné donné par l'autorité de recours sur la possibilité de déposer un recours par voie électronique peut-il obliger l'aut |
| 8C_27/2026 | UV/MV | 0.78 | refine | court refines/interprets a rule | L'état de santé de l'assuré était-il stabilisé au 30 novembre 2023, ce qui justifiait la fin du versement de l'indemnité journalière et la d |

## Operator texts (DE · FR)

- `q01_general_rule` (against, all): Wendet das Gericht nur gefestigte Rechtsprechung auf den medizinischen Sachverhalt einer einzelnen Person an? · Le tribunal applique-t-il uniquement la jurisprudence établie aux faits médicaux d'un cas individuel?
- `q02_verification_level` (against, all): Prüft das Gericht den Sachverhalt nur auf Willkür bzw. offensichtliche Unrichtigkeit? · Le tribunal examine-t-il les faits uniquement sous l'angle de l'arbitraire ou de l'inexactitude manifeste?
- `q03_atsg_principle` (for, uv): Beruht der entscheidende Punkt auf einem Grundsatz, der über das ATSG oder gleichlaufende Regeln auch in der Unfallversicherung gilt? · Le point décisif repose-t-il sur un principe qui s'applique également dans l'assurance-accidents en vertu de la LPGA ou de règles équivalentes?
- `q04_practice_guidance` (for, all): Enthält das Urteil eine Lehre für die Praxis (z. B. eine Fristen- oder Verfahrensfalle), die über den Fall hinaus gilt? · Le jugement contient-il une leçon pour la pratique (par ex. un piège procédural ou relatif aux délais) qui s'applique au-delà du cas concret?
- `q05_general_statement` (for, all): Formuliert das Gericht einen allgemeinen Rechtssatz in eigenen Worten? · Le tribunal formule-t-il une règle juridique générale dans ses propres termes?
- `q06_unfallqualifikation` (for, uv): Fragt die Rechtsfrage nach der Qualifikation eines Ereignisses als Unfall im Sinne von Art. 4 ATSG (z. B. Stolpern, Ausgleiten, Anstossen)? · La question juridique porte-t-elle sur la qualification d'un événement comme accident au sens de l'art. 4 LPGA (par ex. trébuchement, glissade, heurt)?
- `q07_adquanz_pruefung` (for, uv): Handelt es sich um eine Adäquanzprüfung bei psychischen Beschwerden nach einem Unfall, der als mittelschwer im engeren Sinne qualifiziert wurde? · La question porte-t-elle sur un examen de l'adéquation en cas de troubles psychiques suite à un accident qualifié de gravité moyenne au sens strict?
- `q08_abgrenzung_unfallaequivalente` (for, uv): Bezieht sich die Rechtsfrage auf die Abgrenzung einer unfallähnlichen Körperschädigung nach Art. 6 Abs. 2 UVG (z. B. VKB-Plastik-Ruptur als Bandläsion)? · La question juridique porte-t-elle sur la délimitation d'une lésion corporelle assimilée à un accident selon l'art. 6 al. 2 LAA (par ex. rupture de plastie du LCA comme lésion ligamentaire)?
- `q09_invalideneinkommen` (for, iv): Fragt die Rechtsfrage nach der Bestimmung des Invalideneinkommens (z. B. Berechnung, Soziallohn, tatsächliche Leistung)? · La question juridique porte-t-elle sur la détermination du revenu d'invalide (par ex. calcul, salaire social, prestation effective)?
- `q10_valideneinkommen` (for, iv): Fragt die Rechtsfrage nach der Bestimmung des Valideneinkommens (z. B. anhand des zuletzt erzielten Lohns oder hypothetischer Tätigkeiten)? · La question juridique porte-t-elle sur la détermination du revenu sans invalidité (par ex. basé sur le dernier salaire perçu ou sur des activités hypothétiques)?
- `q11_verwertbarkeit_restarbeitsfaehigkeit` (for, iv): Handelt es sich um eine Frage der Verwertbarkeit der medizinisch-theoretischen Restarbeitsfähigkeit auf dem ausgeglichenen Arbeitsmarkt? · La question porte-t-elle sur l'exigibilité de mettre en valeur la capacité résiduelle de travail médico-théorique sur le marché du travail équilibré?
- `q12_revision_rente` (for, iv): Handelt es sich um eine Frage der revisionsweisen Anpassung einer laufenden Invalidenrente (Herabsetzung oder Aufhebung)? · La question porte-t-elle sur l'adaptation révisionnaire (réduction ou suppression) d'une rente d'invalidité en cours?
- `q13_kosten_privatgutachten` (for, uv): Fragt die Rechtsfrage nach der Zulässigkeit von Kostenübernahme für eine private Expertise, wenn der Unfallversicherer seine Abklärungspflicht verletzt hat? · La question juridique porte-t-elle sur la prise en charge des frais d'une expertise privée lorsque l'assureur a violé son devoir d'instruction?
- `q14_ergaenzende_abklaerung` (for, uv): Bezieht sich die Rechtsfrage auf die Notwendigkeit einer ergänzenden medizinischen Abklärung nach Art. 44 ATSG wegen ungenügender Begründung des versicherungsinternen Berichts? · La question juridique porte-t-elle sur la nécessité d'une instruction médicale complémentaire selon l'art. 44 LPGA en raison d'une justification insuffisante du rapport de l'assureur?
- `q15_zulassung_drittauszahlung` (for, iv): Bezieht sich die Rechtsfrage auf die Zulässigkeit der Drittauszahlung von Leistungen an eine unterhaltsberechtigte Person? · La question juridique porte-t-elle sur l'admissibilité du paiement à un tiers de prestations en faveur d'une personne ayant droit à une contribution d'entretien?
- `q16_bemessung_vorzustand` (against, uv): Fragt die Rechtsfrage nach der Bemessung der Integritätsentschädigung bei Vorzuständen, insbesondere wenn eine Verschlimmerung im Zeitpunkt der Festsetzung nicht voraussehbar war? · La question porte-t-elle sur la fixation de l'indemnité pour atteinte à l'intégrité en présence d'un état antérieur, notamment si une aggravation n'était pas prévisible au moment de la fixation?
- `q17_einstellung_natuerliche_kausalitaet` (against, uv): Bezieht sich die Rechtsfrage auf die Einstellung der Leistungen per se wegen fehlender natürlicher Kausalität (Status quo sine vel ante)? · La question porte-t-elle sur la cessation des prestations uniquement en raison de l'absence de causalité naturelle (status quo sine vel ante)?
- `q18_valideneinkommen_hypothetisch` (against, iv): Betrifft die Rechtsfrage die Bestimmung des Valideneinkommens anhand hypothetischer Tätigkeiten statt des zuletzt erzielten Lohns? · La question porte-t-elle sur la détermination du revenu sans invalidité sur la base d'activités hypothétiques plutôt que du dernier salaire perçu?
- `q19_soziallohn` (for, iv): Ist das tatsächlich erzielte Einkommen als Invalideneinkommen anzurechnen, sofern es der erbrachten Arbeitsleistung entspricht und kein Soziallohn vorliegt? · Le revenu effectivement réalisé doit-il être pris en compte comme revenu d'invalide s'il correspond à la prestation fournie et qu'il n'y a pas de salaire social?
- `q20_verfahrensrechtliche_frist` (against, all): Handelt es sich um eine rein verfahrensrechtliche Frage zur Fristwahrung bei elektronischer Eingabe und der Notwendigkeit einer Abgabequittung? · La question porte-t-elle sur des aspects procéduraux tels que le respect du délai pour des envois électroniques ou la nécessité d'une quittance de remise?
