# Top-10 summary audit, Q2 2026 (pool `q2-2026-decided`)

*This is an AI-assisted development audit (Claude, 27 Nov 2026) of the generated summaries. It is not product output and not a lawyer's review.*

The audit read the DE and FR summaries of the 10 highest-ranked decisions against the full judgement (facts, considerations, dispositive) in three rounds. Ranks 11–30 were only skimmed. The labelled errors, with the exact wording of the summary and the correction, are in `review_notes.json` (30 entries); the measurement of the sentence-grounding check is in `grounding_eval.json`. The state described below is that of the summaries stored on 27 Nov 2026. They were regenerated with the final pipeline (`sum-v3`), and the texts are identical to the audited versions.

**Automatically flagged** means that the product's own checks (`meta.checks`, deterministic code plus Apertus) show a warning or problem that points at the error. Anything not marked so is visible only in this document.

## Fixed since the first audit
- **8C_137:** reversed rule on integrity compensation ("die einzelnen Werte zu addieren"), contradicting consid. 5.4; missing remand to the insurer in FR.
- **8C_254:** Italian abbreviations (OAI ×6, LAINF, OAINF); "Einspracheverfügung"; insured made a woman ("piastrelliste italienne"); "erinnert daran" for a first ruling (DE); misattributed IV revision.
- **8C_657:** "stürzte … von einem gecachten Eisen"; the appellant's argument presented as a holding ("verfahrensökonomisch sinnvoll"); "préjudice irréparable"; "ophtalmologisch"; missing "soweit darauf einzutreten".
- **8C_256:** wrong reference (consid. 4) for the cumulative causation requirement; FR self-contradiction on what the cantonal court denied.
- **8C_654:** "Art. 69 Abs. 2" instead of Abs. 1; missing lead point (event congruence against integral imputation under Art. 20 Abs. 2 UVG).
- **8C_344:** UVG principle copied from another case into FR; reversed art. 5 al. 2/3 LAM; reversed consid. 6 holding (FR); "assureur-accidents" for the military insurance.
- **8C_184:** invented "accident de la circulation"; misstated medical evidence (DE); FR role reversal ("médecin-conseil … excluaient").
- **8C_27:** invented remand by the Federal Court; "die Vorinstanz stellte die Taggelder ein"; invented dismissal reason; reasons for stopping the daily allowances misstated; references now 6.3 / 7.2 instead of the cantonal 6.1 / 7.1.
- **8C_459:** "certitude" standard (first occurrence); wrong reference E. 2.2; DE reference 4.3.2.
- **All cases:** outcome repeated in the facts paragraph (now removed or flagged); "soweit darauf einzutreten" / "dans la mesure où il est recevable" added from the dispositive.

## Remaining errors per case

### 1. 8C_137/2025 (fr; Helsana; partly admitted, two remands)
- DE: "Das kantonale Gericht erhöhte die Integritätsentschädigung auf 5 %". The court added 5 % (to 35 %, facts B., consid. 5.5).
- DE: "… der die unfallbedingte Erwerbseinbusse … (E. 4.4.3)". Consid. 4.4.3 is about material congruence, not congruence of the event; the 90 % rule is in consid. 4.4.1.
- FR: "… indemnité pour atteinte à l'intégrité complémentaire de 5 %" is attributed to Helsana, which raised the rate to 30 % (A.e). The cantonal stage is missing; DE and FR contradict each other.
- FR: "non corrigé par une prothèse (art. 36 al. 2 OLAA)". The basis is case law and ch. 1 of annexe 3 (consid. 5.3.4).
- FR: no consideration cited. **Automatically flagged.**
- FR: length (334 words). **Automatically flagged.**

### 2. 8C_254/2025 (it; Suva; admitted; five judges, first ruling)
- DE: does not explain Art. 26bis Abs. 3 IVV (flat 10 % deduction, consid. 7) or Art. 26 IVV (parallelisation, consid. 8.2). "Qualifiziertes Schweigen" (consid. 7.4.1, 7.5) is missing (omission).
- DE: "die Einspracheentscheid" (wrong article). **Automatically flagged.**
- FR: "Le Tribunal fédéral rappelle …" for a question decided for the first time (consid. 5).
- DE and FR cite different considerations. **Automatically flagged (warning).**

### 3. 8C_657/2025 (fr; Suva; rejected as far as admissible; five judges)
- FR: "… révèle la nécessité d'un complément d'instruction sur un point nouveau (consid. 3)". This second limb of the exception is not in consid. 3.
- DE and FR: a generalisation is attributed to consid. 5.2 ("bei veränderten Umständen" / "lorsque les circonstances …"). Consid. 5.2 only states the binding effect; the case-specific reason is in consid. 5.3.
- DE and FR: the rule that the court must as a rule order a court expert opinion (consid. 3, BGE 137 V 210) is missing. DE facts also omit the Federal Court's earlier remand of 20 March 2024.
- FR: length (354 words). **Automatically flagged.**

### 4. 8C_256/2025 (fr; Suva; partly admitted, remand to the cantonal court; five judges)
- DE: "Die fast vier Jahre andauernde vollständige Arbeitsunfähigkeit". Consid. 5.3.2 says "presque totale … quatre ans et huit mois". DE and FR contradict each other.
- DE and FR: the court's benchmark of "près de trois ans" is missing (omission).

### 5. 8C_654/2024 (fr; Suva; rejected)
- DE: "ab September 2016 eine halbe und ab September 2016 eine ganze Rente". The half pension ran from 1 Oct 2013 to 31 Aug 2016 (A.d). **Automatically flagged** (same date twice in one sentence).
- DE and FR: the two paragraphs of Art. 32 UVV are conflated. Abs. 1 concerns only material congruence (consid. 5.3.2); the absence of a pre-existing IV pension belongs to Abs. 2 (consid. 5.3.3).
- FR: "seules les prestations AI consécutives à l'événement assuré … (consid. 4.1.2)". That consideration concerns daily allowances; for the pension the court applies integral imputation (consid. 5.3.1). The sentence contradicts the FR's own third paragraph.
- FR: "juin 2016 à juin 2017". The period runs from 1 Sept 2016 to 30 June 2017 (consid. 4.3).

### 6. 8C_344/2025 (fr; military insurance (Suva); rejected as far as admissible)
- DE: "Antizäsion" is not a word (proof of pre-existence).
- DE: "Suvaarzt" in a military-insurance case. **Automatically flagged.**
- DE: "solange der Status quo sine vel ante nicht wiederhergestellt ist (E. 3.1)" is a UVG formula from another case; the core of consid. 3.2 is the presumption of Art. 5 MVG and proof "avec certitude". **Automatically flagged** (passage copied from a few-shot example).
- DE and FR: the second holding (consid. 6: the dispute also covered the integrity pension under Art. 48 MVG) is missing.

### 7. 8C_184/2026 (de; AXA; partly admitted, remand to the cantonal court)
- DE: the lead point of consid. 5.1 is missing. Benefits may be stopped without a Rückkommenstitel, also retroactively, provided the insurer does not reclaim them. DE and FR cite different considerations; **automatically flagged (warning)**, but not the omission itself.
- FR: "… rétroactivement s'il nie le lien de causalité naturelle (consid. 5.1)" drops the court's condition (no repayment).
- FR: "… estimant que le statu quo ante avait été atteint". The insurer denied any causation (A.b).

### 8. 8C_27/2026 (fr; SWICA; rejected)
- DE: "war danach als Küchenchef tätig". He was chef de salle at B. Sàrl from July 2021, before the accident (A.a).
- DE: "(E. 7.2 der Vorinstanz)". Consid. 7.2 is the Federal Court's own reasoning. Consid. 4.1, which DE cites for the stabilisation, restates the cantonal court. **Automatically flagged for E. 4.1** (cited consideration restates the lower court).
- FR: 148 words; opens with an unclear subject ("Il retient …"); the stabilisation point is missing.

### 9. 8C_470/2025 (de; Suva premiums; rejected)
- DE: "Im vorliegenden Fall qualifizierte es die Verträge als Umgehungsgeschäft". This is the cantonal finding (consid. 4.2); the Federal Court only checks it for arbitrariness (consid. 5.1). **Partly automatically flagged** (the warning on the cited consid. 4.2).
- DE and FR: the legal basis is missing (Art. 1a UVG, Art. 1 UVV, Art. 10 ATSG; subcontractors are as a rule employees, consid. 3.2).
- FR: "placement de personnel". The missing authorisation was for location de services (consid. 4.2).
- FR: "… absence de justification commerciale … (consid. 5.1)". Reason not in the judgement.
- FR: length (444 words). **Automatically flagged.**

### 10. 8C_459/2025 (de; Suva; rejected)
- DE and FR: the lead point of consid. 4.2.2 is missing (physiotherapy, strength training and MTT do not delay case closure under Art. 19 Abs. 1 UVG).
- FR: "… évolution certaine vers une arthrose …". The test is foreseeable as probable (consid. 4.4.2), not certain.
- FR: length (378 words). **Automatically flagged.**

## Ranks 11–30 (skim only)
Major errors found in 8C_681 FR, 8C_689 FR, 8C_686 FR, 8C_365 DE and 8C_738 DE (French words left in, automatically flagged). The 8C_349 FR repair artefact is gone, and the early outcome there is automatically flagged. Details are in `review_notes.json`. The other 14 skimmed cases showed no critical error at skim depth.

## What the product checks automatically
Deterministic checks:
- consideration and article references exist in the judgement
- outcome and remand addressees against the dispositive
- statute abbreviations and terms of art in the right language; words carried over from the judgement's language
- outcome stated in the facts; broken text and wrong articles
- passages copied from few-shot examples
- considerations that only restate the cantonal court or a party
- the same date twice in a sentence; figures absent from the judgement
- length

An Apertus sentence-grounding check (supporting passage per sentence, verified in code) was measured and is **off**: it flagged 6 of 18 labelled errors, but 33 % of all sentences, and 37 of its 42 flags in the top 10 fell on sentences audited as correct (`grounding_eval.json`). The remaining substantive errors (a fact misread, a holding conflated, a lead point missed) are not caught by any automatic check. They need the lawyer's reading.
