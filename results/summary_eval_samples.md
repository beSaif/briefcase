# DE/FR summaries: Suva's human version vs. ours

Leave-one-out: the pipeline (`plan`, `apertus-v1-5-70b`) never saw the human summary of the judgement it summarises. Set `test`. Numbers in `results/summary_eval.json`.

## How the outputs compare when you read them next to Suva's versions

These notes come from reading about 20 held-out test and dev cases side by side with the human summaries (six of them are reproduced below). A Suva lawyer is the real judge here, so this reading counts for more than the overlap scores.

**Where ours are on par:**
- They follow the most recent house pattern (LC4/VIL 2026): facts in 1-3 sentences, then "Das Bundesgericht erinnert daran, dass … (E. 3.1)" / "Le Tribunal fédéral rappelle que … (consid. 3.1)", then "Im konkreten Fall …" / "En l'espèce …", then the one-line outcome "Die Beschwerde der Versicherten wird abgewiesen." / "Le recours de l'assurée est rejeté.".
- Consideration references are real, and usually the same ones the lawyer cited. In 8C_508 and 8C_613 they are largely the same as the human's.
- The outcome is correct in all 43 test cases. The automatic check reports 42/43 for FR; the one miss (8C_318) was checked by hand and is correct.
- Statute abbreviations and terms of art are native in each language: UVV/OLAA, Einspracheentscheid / décision sur opposition, Suvaarzt / médecin de la Suva, Valideneinkommen / revenu sans invalidité.
- Suva is always "die Suva" / "la Suva", never CNA. Amounts are written CHF …; five-judge and published decisions are marked.

**Where ours are weaker:**
1. **They put the principle second.** FRT's summaries (two thirds of the examples) start from the principle the court states, often with no facts at all (8C_366, 8C_348, 8C_720). Ours usually tell the case first, and on cases decided on general evidence grounds they sometimes lead with a standard formula, not with the point Suva will remember. In 8C_720 the lawyer leads with "the refusal of benefits implicitly covers the dental costs"; we lead with the probative value of expert reports.
2. **Copied facts or roles (worst error seen).** In 8C_508 DE the facts say "nach einem Sturz mit Fersenbeinbruch" (calcaneus fracture). That comes from a few-shot example (8C_72); the judgement is about a tibial-plateau fracture after an e-bike collision, and the FR version is correct. In 8C_720 DE the court expert is called "Suvaarzt". The prompt forbids copying content from the examples, but it still happens. The lawyer must read the facts sentence critically.
3. **Legal reasoning reversed (seen once).** In 8C_626 both versions say the recommendations of the Ad-hoc-Kommission may be departed from "ohne triftigen Grund" / "sans motif pertinent". The court says a good reason is required ("triftiger Grund"), and in this case one existed.
4. **Mixing languages when a term is missing.** In 8C_348 DE we wrote "bei einem leichten traumatisme cranio-cérébral". In 8C_458 FR, "Ersatzkasse" and "Notstandsabkommen" stayed German: the French terms "caisse supplétive" and "convention d'état de besoin" are attested only in that case's own summary, which leave-one-out withholds. A detector for this now flags it as a problem (it found 3 of 86 test texts, and 0 of the 110 human texts). It was added after the test run.
5. **French runs long** (median about 270 words vs 236 human; some cases 380-430). It follows the long native French few-shots (LC4). German is on target (218 vs 206).
6. **German phrasing.** Occasional calques from French judgements ("Exigibilität" for Zumutbarkeit, "Suspendierung" for Einstellung). Occasional odd phrasing ("Das Bundesgericht bestätigt die Beschwerde der Suva"). In the test outputs a reference sometimes appears after the subject ("Das Bundesgericht (E. 5.1) erinnert"); this is now moved to the end of the sentence (a post-test fix).
7. **Statutes.** In 2 of about 180 article citations the statute was wrong: "art. 37 OLAA" in an IV case (should be RAI), and "Art. 52 ATSV" for Art. 52 ATSG. The verifier flags both to the lawyer but could not repair them.

**Where ours are stronger than some human versions:** several of the human translations show translationese (8C_318 DE "Einspruchsfrist", 8C_185 FR "gribouillage fécal", garbled sentences in 8C_498 FR). Ours read as native text in both languages.


## 8C_613/2025 (Assurance-accidents (remise de l'obligation de restituer; bonne foi); judgement in fr; dispositive: admitted; human author Villa Rebeca (VIL))

*Our case note:* principles at consid. ['3.1', '3.2', '3.3'], application at ['5.2.2']; reference check {'confirmed': ['3.1', '3.2', '3.3', '5.2.2'], 'reanchored': [], 'dropped': [], 'unchecked': []}


### DE (274 words ours vs 261 human; ROUGE-L 0.26, chrF 56.8)

**Suva (human)**

Ein Versicherter bezog nach einem Schulterunfall Taggelder der Suva. Die Suva forderte von ihm später die Rückerstattung von CHF 16'751.65, da das für die Tätigkeit bei einem Arbeitgeber ausgerichtete Taggeld zu hoch berechnet worden war. Der Versicherte ersuchte um Erlass der Rückerstattungspflicht und berief sich auf seinen guten Glauben sowie auf seine schwierige finanzielle Lage.

Das Bundesgericht erinnert daran, dass der Erlass kumulativ den guten Glauben und eine grosse Härte voraussetzt (Art. 25 Abs. 1 ATSG). Der gute Glaube ist ausgeschlossen, wenn der Versicherte bei gebotener Aufmerksamkeit hätte erkennen können, dass die Leistungen unrechtmässig bezogen wurden, insbesondere bei grober Fahrlässigkeit. Die Prüfung der zumutbaren Aufmerksamkeit ist eine Rechtsfrage, die das Bundesgericht frei überprüft (E. 3.1 bis 3.3).

Im vorliegenden Fall erwog das Bundesgericht, dass das kantonale Gericht den Umstand ausgeblendet hatte, dass die vom Versicherten aufgrund seiner verschiedenen Tätigkeiten kumuliert bezogenen Taggelder deutlich höher waren als die vor dem Unfall erzielten Einkünfte. Insgesamt beliefen sie sich auf rund CHF 7'770.- pro Monat, also fast doppelt so viel wie die früheren Einkünfte von ungefähr CHF 4'000.-. Mit anderen Worten hatte das kantonale Gericht den Sachverhalt offensichtlich unrichtig und unvollständig festgestellt, was an Willkür grenzt (E. 5.2.1).

Zwar musste der Versicherte den Fehler nicht zwingend bereits bei blosser Lektüre des ursprünglichen Schreibens erkennen. Nach Erhalt der Zahlungen hätte er jedoch reagieren müssen, da diese im Vergleich zu seinen früheren Löhnen beim betreffenden Arbeitgeber offensichtlich unverhältnismässig waren. Dass er sich nicht erkundigte, stellt eine grobe Fahrlässigkeit dar, welche den guten Glauben ausschliesst (E. 5.2.2).

Die Beschwerde der Suva wird gutgeheissen; der Erlass wird verweigert.

**Ours**

Die Suva sprach dem Versicherten für die Folgen einer Schulterverletzung ab dem 21. September 2020 Taggelder zu. Da die ausgerichteten Beträge deutlich über den vor dem Unfall erzielten Einkünften lagen, forderte die Suva die zu viel bezahlten Leistungen zurück. Der Versicherte beantragte die Rückerstattung zu erlassen und berief sich auf seine Gutgläubigkeit. Die Suva verweigerte die Erlassgewährung, was das kantonale Gericht aufhob und die Sache zur Prüfung der finanziellen Härte an die Suva zurückwies. Die Suva gelangte ans Bundesgericht.

Das Bundesgericht erinnert daran, dass die Rückerstattung unrechtmässig bezogener Leistungen nur erlassen wird, wenn die versicherte Person gutgläubig war und die Rückerstattung sie in eine finanzielle Notlage bringt (Art. 25 Abs. 1 ATSG; E. 3.1). Die Gutgläubigkeit fehlt jedoch, wenn die versicherte Person eine grobe Nachlässigkeit begangen hat, indem sie nicht das Mindestmass an Aufmerksamkeit aufgewendet hat, das von einer Person in einer vergleichbaren Lage erwartet werden darf (E. 3.2). Die Prüfung dieser Sorgfaltspflicht ist eine Rechtsfrage, die das Bundesgericht frei überprüft (E. 3.3).

Im konkreten Fall hätte der Versicherte bei gebührender Aufmerksamkeit erkennen müssen, dass die ausgerichteten Taggelder die vor dem Unfall erzielten Einkünfte bei weitem überstiegen. Die monatlichen Bruttolöhne bei B. SA lagen deutlich unter dem Betrag, der ihm allein für diese Tätigkeit als Taggeld ausbezahlt wurde. Es kann von einer versicherten Person erwartet werden, dass sie bei einem solchen offensichtlichen Missverhältnis zwischen Leistungen und vorherigem Einkommen nachfragt oder zumindest die Verwaltung informiert. Indem der Versicherte untätig blieb, hat er eine grobe Nachlässigkeit begangen, die seine Gutgläubigkeit ausschliesst (E. 5.2.2).

Die Beschwerde der Suva wird gutgeheissen. Das Urteil des kantonalen Gerichts wird aufgehoben und der Einspracheentscheid der Suva vom 1. Dezember 2022 bestätigt.

*Verification:* considerations cited ['3.1', '3.2', '3.3', '5.2.2'] (not in judgement: []); articles ['Art. 25 ATSG']; outcome stated `admitted` vs dispositive `admitted`; few-shots ['4A_106/2025', '8C_626/2024', '8C_656/2024', '8C_535/2024']


### FR (213 words ours vs 258 human; ROUGE-L 0.35, chrF 49.7)

**Suva (human)**

Un assuré percevait des indemnités journalières de la Suva après un accident à l’épaule. La Suva lui a ensuite réclamé la restitution de CHF 16'751.65, au motif que l’indemnité versée pour l’activité auprès d’un employeur avait été calculée trop largement. L’assuré a demandé la remise, invoquant sa bonne foi et sa situation financière difficile.

Le Tribunal fédéral rappelle que la remise suppose cumulativement la bonne foi et une situation difficile (art. 25 al. 1 LPGA). La bonne foi est exclue lorsque l’assuré pouvait reconnaître, avec l’attention exigible, que les prestations étaient indues, notamment en cas de négligence grave. L’examen de l’attention exigible relève du droit, que le Tribunal fédéral revoit librement (consid. 3.1 à 3.3).

En l’espèce, le Tribunal fédéral a considéré que le Tribunal cantonal avait occulté le fait que les indemnités journalières cumulées perçues par l’assuré – en raison de ses différentes activités – étaient largement supérieures au revenus perçus avant l’accident. Le total atteignait environ CHF 7'770.- par mois, soit presque le double des revenus antérieurs d’environ CHF 4'000.-. En clair, le Tribunal cantonal avait établi les faits de manière manifestement inexacte et incomplète, ce qui confine à l'arbitraire (consid. 5.2.1).

Si l’assuré ne devait pas nécessairement déceler l’erreur à la seule lecture du courrier initial, il aurait dû réagir une fois les versements reçus, ceux-ci étant manifestement disproportionnés par rapport à ses salaires antérieurs auprès de l’employeur concerné. Son omission de se renseigner constitue une négligence grave, excluant la bonne foi (consid. 5.2.2).

Le recours de la Suva est admis; la remise est refusée.

**Ours**

La Suva recourt contre un arrêt cantonal qui a admis la bonne foi de l'assuré et renvoyé la cause pour examiner la condition financière de la remise de l'obligation de restituer des indemnités journalières versées en trop. Le Tribunal fédéral rappelle que la remise suppose cumulativement la bonne foi de l'intéressé et que la restitution le mettrait dans une situation difficile (art. 25 al. 1 LPGA). La bonne foi est exclue d'emblée en cas de négligence grave, soit lorsque l'ayant droit ne se conforme pas à ce qui peut raisonnablement être exigé d'une personne capable de discernement (consid. 3.2).

En l'espèce, l'assuré a perçu des indemnités journalières totalisant près de CHF 7'770.- par mois, soit près du double des CHF 4'000.- qu'il touchait avant l'accident, alors que ses salaires mensuels bruts chez B. SA étaient bien inférieurs à CHF 4'032.-.

Le Tribunal fédéral retient qu'il incombait à l'assuré, avec un minimum d'attention, de constater cette différence manifeste dès la perception des prestations et de se renseigner auprès de la Suva ou de son employeur. En s'abstenant de toute vérification, il a commis une négligence grave excluant sa bonne foi (consid. 5.2.2). Le recours de la Suva est admis. L'arrêt cantonal est annulé et la décision sur opposition du 1 er décembre 2022 confirmée.

*Verification:* considerations cited ['3.2', '5.2.2'] (not in judgement: []); articles ['art. 25 LPGA']; outcome stated `admitted` vs dispositive `admitted`; few-shots ['8C_351/2025', '8C_176/2025', '8C_318/2025', '8C_178/2025']


## 8C_525/2025 (Assurance-accidents (révision; rente d'invalidité); judgement in fr; dispositive: rejected; human author Lüthi Christophe (LC4))

*Our case note:* principles at consid. ['3.1.1', '4.1.2'], application at ['4.2']; reference check {'confirmed': ['3.1.1', '4.1.2', '4.2'], 'reanchored': [], 'dropped': [], 'unchecked': []}


### DE (215 words ours vs 217 human; ROUGE-L 0.23, chrF 53.0)

**Suva (human)**

Ein im Jahr 2004 verletzter Arbeiter (Steinschlag) erhielt eine UVG-Rente auf der Grundlage eines Invaliditätsgrades von 36 %. Im Juni 2018 beantragte er eine Revision und machte eine Verschlechterung seiner psychischen Beschwerden geltend, die seit 2016 zu einer vollständigen Arbeitsunfähigkeit geführt habe. Die Suva erkannte schliesslich eine Invalidität von 100 % ab Juni 2018 an, was der Versicherte mit dem Begehren einer rückwirkenden Ausrichtung anfocht.

Das Bundesgericht erinnert zunächst daran, dass die prozessuale Revision (Art. 53 ATSG) insbesondere das Vorliegen erheblicher neuer Tatsachen (unechte Noven) voraussetzt, die bereits vor dem ursprünglichen Entscheid bestanden, jedoch trotz aller Sorgfalt nicht bekannt waren (E. 3.1.2). Im vorliegenden Fall hatten die psychischen Beschwerden vor 2014 keinen Einfluss auf die Arbeitsfähigkeit; ihre spätere Verschlechterung stellt daher keine neue Tatsache im Sinne dieser Bestimmung dar (E. 3.4).

Hinsichtlich der Revision nach Art. 17 ATSG hält das Bundesgericht fest, dass eine Rentenerhöhung bei Rückfall oder Spätfolgen frühestens ab dem Zeitpunkt des Revisionsgesuchs wirksam wird, sofern keine laufende medizinische Behandlung vorliegt (E. 4.1.2). Es ist nicht erforderlich, den genauen Beginn der vollständigen Arbeitsunfähigkeit festzustellen, wenn diese im Zeitpunkt des Gesuchs bereits gegeben ist (E. 4.4).

Da das Revisionsgesuch im Juni 2018 eingereicht wurde, kann die ganze Rente somit erst ab diesem Zeitpunkt zugesprochen werden, auch wenn die Arbeitsunfähigkeit bereits zuvor bestand. Die Beschwerde wird abgewiesen.

**Ours**

Die Revision einer formell rechtskräftigen Verfügung nach Art. 53 Abs. 1 ATSG setzt voraus, dass der Versicherte oder der Unfallversicherer nachträglich erhebliche neue Tatsachen oder Beweismittel findet, die bereits vor dem Entscheid bestanden, aber nicht bekannt waren oder nicht beigebracht werden konnten (E. 3.1.1). Im konkreten Fall lagen die medizinischen Berichte zum psychischen Gesundheitszustand zwar vor der ursprünglichen Rentenverfügung vom 16. Mai 2014 vor, belegten jedoch keine Arbeitsunfähigkeit aus psychischen Gründen vor diesem Zeitpunkt. Die psychischen Beschwerden hatten sich erst nach 2014 verschlechtert und führten erst ab Januar 2016 zu einer vollständigen Arbeitsunfähigkeit. Die Voraussetzungen für eine prozessuale Revision der Verfügung vom 16. Mai 2014 sind daher nicht erfüllt.

Für die Erhöhung der Invalidenrente nach Art. 17 Abs. 1 ATSG ist der Zeitpunkt des Eintritts der anspruchsbegründenden Änderung massgeblich. Bei einer erst nachträglich geltend gemachten Verschlechterung des Gesundheitszustands beginnt der Anspruch auf die höhere Rente grundsätzlich mit der Einreichung des Revisionsgesuchs, es sei denn, ein medizinischer Endzustand wäre bereits erreicht oder der Versicherte hätte früher ein Gesuch stellen müssen (E. 4.1.2 und 4.2). Da der Versicherte erst im Juni 2018 um Revision ersuchte und keine medizinische Behandlung mehr zur Verbesserung der Arbeitsfähigkeit vorgesehen war, ist die Erhöhung des Invaliditätsgrades auf 100 % korrekterweise erst ab Juni 2018 zu gewähren.

Die Beschwerde des Versicherten wird abgewiesen.

*Verification:* considerations cited ['3.1.1', '4.1.2', '4.2'] (not in judgement: []); articles ['Art. 53 ATSG', 'Art. 17 ATSG']; outcome stated `rejected` vs dispositive `rejected`; few-shots ['8C_313/2024', '8C_72/2025', '4A_106/2025', '8C_687/2024']


### FR (260 words ours vs 233 human; ROUGE-L 0.37, chrF 54.8)

**Suva (human)**

Un ouvrier blessé en 2004 (chute de pierre) a été mis au bénéfice d’une rente LAA fondée sur un taux de 36 %. En juin 2018, il demande une révision, invoquant une aggravation de troubles psychiques ayant conduit à une incapacité totale de travail dès 2016. La SUVA a finalement reconnu une invalidité de 100 % dès juin 2018, ce que l’assuré contestait en demandant un effet rétroactif.

Le Tribunal fédéral rappelle d’abord que la révision procédurale (art. 53 LPGA) suppose notamment des faits nouveaux importants (pseudo-nova) existant déjà avant la décision initiale mais inconnus malgré toute diligence (consid. 3.1.2). En l’espèce, les troubles psychiques n’avaient pas d’incidence sur la capacité de travail avant 2014; leur aggravation ultérieure ne constitue donc pas un fait nouveau au sens de cette disposition (consid. 3.4).

S’agissant de la révision sous l’angle de l’art. 17 LPGA, le Tribunal fédéral rappelle que l’augmentation de la rente en cas de rechute ou séquelles tardives prend effet au plus tôt au moment de la demande de révision, sauf traitement médical en cours (consid. 4.1.2). Il n’est pas nécessaire de déterminer précisément quand l’incapacité totale a débuté si elle est déjà réalisée au moment de la demande (consid. 4.4).

En l’espèce, la demande ayant été déposée en juin 2018, la rente entière ne peut être accordée qu’à partir de cette date, même si l’incapacité existait déjà auparavant. Le recours est rejeté.

**Ours**

L'assuré, ouvrier sur un chantier, a été victime d'un accident le 23 mars 2004 ayant causé des fractures et des troubles psychiques. Une rente d'invalidité de 36 % lui a été octroyée dès le 1 er décembre 2010. Le 11 juin 2018, il a demandé la révision de sa rente, invoquant une aggravation de ses troubles psychiques entraînant une incapacité totale de travail depuis janvier 2016. La Suva a augmenté la rente à 100 % dès le 1 er juin 2018. L'assuré conteste cette date, réclamant une rente entière dès le 1 er janvier 2016 ou dès l'accident.

Le Tribunal fédéral rappelle que la révision d'une décision administrative selon l'art. 53 al. 1 LPGA suppose l'existence de faits ou moyens de preuve nouveaux importants qui existaient déjà au moment du jugement initial mais n'avaient pas pu être produits ou prouvés à l'époque (consid. 3.1.1). Il retient également que la révision d'une rente d'invalidité selon l'art. 17 al. 1 LPGA ne peut pas fixer le début du droit à la rente augmentée avant la date de la demande de révision, sauf si un traitement médical est achevé ou si l'assuré aurait dû déposer une demande plus tôt (consid. 4.1.2). En l'espèce, les troubles psychiques n'ont pas entraîné d'incapacité de travail avant la décision du 16 mai 2014 et la demande de révision a été déposée en juin 2018. Conformément à la jurisprudence, l'augmentation du taux d'invalidité à 100 % ne peut donc prendre effet qu'à partir du mois du dépôt de la demande de révision.

Le recours de l'assuré est rejeté.

*Verification:* considerations cited ['3.1.1', '4.1.2'] (not in judgement: []); articles ['art. 53 LPGA', 'art. 17 LPGA']; outcome stated `rejected` vs dispositive `rejected`; few-shots ['8C_72/2025', '8C_351/2025', '8C_179/2025', '8C_334/2025']


## 8C_508/2025 (Assurance-accidents (indemnité pour atteinte à l'intégrité); judgement in fr; dispositive: rejected; human author Lüthi Christophe (LC4))

*Our case note:* principles at consid. ['3.1', '3.3', '3.4'], application at ['6.2', '6.3']; reference check {'confirmed': ['3.1', '3.3', '3.4', '6.2', '6.3'], 'reanchored': [], 'dropped': [], 'unchecked': []}


### DE (195 words ours vs 176 human; ROUGE-L 0.28, chrF 55.3)

**Suva (human)**

Eine Versicherte wurde am Knie von einem Elektrofahrrad angefahren und erlitt eine Fraktur des lateralen Tibiaplateaus rechts, die operativ behandelt werden musste. Der Unfallversicherer sprach ihr eine Integritätsentschädigung von 10 % zu. Die Versicherte focht diesen Satz an und machte geltend, es bestehe ein Risiko einer Entwicklung zu einer schweren Arthrose, die einen Satz von 20 bis 30 % rechtfertigen könnte.

Das Bundesgericht erinnert zunächst daran, dass die Integritätsentschädigung einen immateriellen Schaden ausgleicht und auf objektiven medizinischen Kriterien beruht (E. 3.1). Hinsichtlich einer voraussehbaren Verschlimmerung (Art. 36 Abs. 4 UVV) ist diese nur zu berücksichtigen, wenn ihr Eintritt überwiegend wahrscheinlich und ihr Ausmass medizinisch quantifizierbar ist (E. 3.3). Schliesslich hat die Beurteilung grundsätzlich auf der Grundlage des unkorrigierten Gesundheitszustands zu erfolgen, insbesondere unabhängig von einer allfälligen Prothese (E. 3.4).

Im vorliegenden Fall ist lediglich eine Entwicklung zu einer mittelgradigen femorotibialen Arthrose hinreichend wahrscheinlich; eine schwere Arthrose oder der Einsatz einer Prothese bleiben hingegen hypothetisch. Der Satz von 10 % wird daher bestätigt. Eine spätere Revision bleibt bei erheblicher Verschlimmerung möglich. Die Beschwerde der Versicherten wird abgewiesen.

**Ours**

Der Versicherten wurde nach einem Sturz mit Fersenbeinbruch am rechten Knie eine Integritätsentschädigung von 10 % zugesprochen. Sie beantragte vor Bundesgericht eine Erhöhung auf mindestens 20–30 %, da eine schwere Gonarthrose und die Notwendigkeit einer Knieprothese zu erwarten seien.

Das Bundesgericht hat die Beschwerde abgewiesen (E. 7). Es hält fest, dass die Integritätsentschädigung sich nach dem aktuellen medizinischen Zustand bemisst und nicht nach hypothetischen, nicht quantifizierbaren Verschlechterungen (E. 3.1). Eine voraussichtliche Verschlimmerung darf nur berücksichtigt werden, wenn sie mit überwiegender Wahrscheinlichkeit eintritt und medizinisch ausgewiesen ist (E. 3.3).

Im konkreten Fall ist eine Entwicklung zu einer schweren Arthrose zwar möglich, aber nicht im erforderlichen Beweisgrad wahrscheinlich; die Ärzte beschrieben eine aktuell schmerzfreie und ungehinderte Gehfähigkeit (E. 6.2). Der beratende Arzt des Unfallversicherers hat den aktuellen Zustand korrekt gewürdigt und den 10 %-Satz unter Berücksichtigung der bestehenden Instabilität und Hyperlaxität festgelegt. Selbst wenn eine spätere Verschlimmerung denkbar ist, bleibt eine Revision nach Art. 36 Abs. 4 Satz 2 UVV möglich, sobald sich eine erhebliche und voraussichtliche Verschlechterung medizinisch nachweisen lässt (E. 6.3). Da keine triftigen Gründe bestehen, von der Einschätzung des beratenden Arztes abzuweichen, bleibt die Integritätsentschädigung bei 10 %.

Die Beschwerde der Versicherten wird abgewiesen.

*Verification:* considerations cited ['7', '3.1', '3.3', '6.2', '6.3'] (not in judgement: []); articles ['Art. 36 UVV']; outcome stated `rejected` vs dispositive `rejected`; few-shots ['8C_72/2025', '8C_275/2025', '8C_78/2025', '8C_313/2024']


### FR (237 words ours vs 186 human; ROUGE-L 0.50, chrF 62.2)

**Suva (human)**

Une assurée, heurtée au genou par un vélo électrique, a subi une fracture du plateau tibial latéral droit nécessitant une opération. L’assureur-accidents a reconnu son droit à une indemnité pour atteinte à l’intégrité de 10 %. L’assurée a contesté ce taux, faisant valoir un risque d’évolution vers une arthrose grave pouvant justifier un taux de 20 à 30 %.

Le Tribunal fédéral rappelle d’abord que l’indemnité pour atteinte à l’intégrité vise à compenser un préjudice immatériel, sur la base de critères médicaux objectifs (consid. 3.1). S’agissant de l’aggravation prévisible (art. 36 al. 4 OLAA), celle-ci ne doit être prise en compte que si sa survenance est vraisemblable et son importance quantifiable sur le plan médical (consid. 3.3). Finalement, l’évaluation doit se faire en principe sur la base de l’état de santé non corrigé, notamment indépendamment d’une éventuelle prothèse (consid. 3.4).

En l’espèce, seule une évolution vers une arthrose fémoro-tibiale moyenne est suffisamment vraisemblable; une arthrose grave ou la pose d’une prothèse demeurent hypothétiques. Le taux de 10 % est ainsi confirmé. Une révision ultérieure reste possible en cas d’aggravation importante. Le recours de l’assurée est rejeté.

**Ours**

Une assurée a été renversée par un vélo électrique le 12 décembre 2021, ce qui a provoqué une fracture du plateau tibial latéral droit. L'assureur-accidents a alloué une indemnité pour atteinte à l'intégrité de 10 %, confirmée sur opposition puis par le tribunal cantonal. L'assurée recourt au Tribunal fédéral, demandant un taux d'au moins 20 à 30 % en invoquant une aggravation prévisible de l'arthrose fémoro-tibiale latérale pouvant nécessiter une prothèse.

Le Tribunal fédéral rappelle que l'indemnité pour atteinte à l'intégrité se fixe selon l'état de santé actuel, sur la base de facteurs médicaux objectifs et du barème de l'annexe 3 à l'OLAA (consid. 3.1). Une aggravation prévisible peut être prise en compte, mais uniquement si elle est vraisemblable et quantifiable sur la base de constatations médicales (consid. 3.3). En cas d'implantation d'une prothèse, l'indemnité se calcule sur l'état de santé non corrigé (consid. 3.4).

En l'espèce, l'évolution vers une arthrose fémoro-tibiale latérale est prévisible, mais son importance n'est pas quantifiable au degré de la vraisemblance prépondérante. Aucun élément médical ne permet d'établir qu'une arthrose grave nécessitant une prothèse se développera avec certitude. Le taux de 10 % retenu par le médecin-conseil, tenant compte de l'instabilité et de l'hyperlaxité séquellaires, est donc conforme au droit. Une révision au sens de l'art. 36 al. 4 OLAA reste possible en cas d'aggravation importante et prévisible, fondée sur des constatations médicales futures (consid. 6.3).

Le recours de l'assurée est rejeté.

*Verification:* considerations cited ['3.1', '3.3', '3.4', '6.3'] (not in judgement: []); articles ['art. 36 OLAA']; outcome stated `rejected` vs dispositive `rejected`; few-shots ['8C_72/2025', '8C_223/2025', '8C_525/2025', '8C_356/2025']


## 8C_626/2024 (Unfallversicherung (Pflegeleistung); judgement in de; dispositive: rejected; human author Frei Thomas (FRT))

*Our case note:* principles at consid. ['4.2.5', '4.2.2', '4.2.4'], application at ['4.3.1']; reference check {'confirmed': ['4.2.5', '4.2.2', '4.2.4', '4.3.1'], 'reanchored': [], 'dropped': [], 'unchecked': []}


### DE (246 words ours vs 333 human; ROUGE-L 0.24, chrF 47.8)

**Suva (human)**

Die SWICA sprach einem Tetraplegiker, welcher in einer Institution lebt und durch die Spitex gepflegt wird, einen monatlichen Betrag von CHF 3'091.39 für Hilfe und Pflege zu Hause zu. Das kantonale Gericht erhöhte diese Leistung auf CHF 7'455.26 (CHF 3'340.76 gemäss Art. 18 Abs. 1 UVV und CHF 4'114.50 gemäss Art. 18 Abs. 2 Bst. b UVV). Mit Beschwerde in öffentlich-rechtlichen Angelegenheiten beantragte die SWICA unter Berufung auf die Empfehlung der Ad-hoc-Kommission Schaden UVG Nr. 01/2022 «Hilfe und Pflege zu Hause», dem Versicherten insgesamt CHF 7'288.50 zuzusprechen (CHF 1'672.15 gemäss Art. 18 Abs. 1 UVV und CHF5'616.35 gemäss Art. 18 Abs. 2 Bst. b UVV).

Streitig war einzig, ob die Leistungspositionen «Massnahmen zur Dekubitusprophylaxe (10616)», «Lagerung des Patienten (10501)», «Kompressionsstrümpfe (10115)» sowie «Nägel schneiden Finger (10108)» als medizinische Pflege im Sinne von Art. 18 Abs. 1 UVV (mit einem Stundenansatz von CHF 99.96) oder als nichtmedizinische Hilfe gemäss Art. 18 Abs. 2 Bst. b UVV (mit einem Stundenansatz von CHF 90.-) zu qualifizieren sind.

Die Empfehlungen der Ad-hoc-Kommission Schaden UVG haben eine gewisse Bedeutung für die Rechtsgleichheit, sind aber für das Bundesgericht nicht verbindlich und dürfen einen Rechtsanspruch nicht über Gesetz und Verordnung hinausgehend einschränken. Vorliegend gab es einen triftigen Grund für ein Abweichen von der Empfehlung.

Für welche Massnahmen und in welchem Umfang die einzelnen Sozialversicherer unter dem Titel «Hauspflege» aufzukommen haben, entscheidet sich nach den je spezifischen Grundlagen, weshalb der Unfallversicherer auch für behandlungspflegerische Massnahmen (ausnahmsweise inklusive der akzessorischen Grundpflege) aufzukommen hat, die nicht in Art. 7 Abs. 2 Bst. b KLV aufgeführt sind. Der Unfallversicherer hat gemäss Art. 21 Abs. 1 Bst. d UVG auch für Pflegemassnahmen aufzukommen, die erforderlich sind, um den Versicherten vor einer wesentlichen Beeinträchtigung des Gesundheitszustands zu bewahren. Damit von einer medizinischen Pflege gesprochen werden kann, braucht es eine ärztliche Anordnung oder wenigstens, dass die Massnahme nach der Aktenlage medizinisch indiziert ist. Das Bundesgericht qualifizierte die vier Massnahmen als medizinisch indiziert und bestätigte das kantonale Urteil.

Unbestritten war, dass diese Leistungen ausserhalb der Hilflosenentschädigung anfallen.

Fünfer-Entscheid

**Ours**

Der Versicherte erlitt am 7. Juli 2020 eine sensomotorisch komplette Tetraplegie und lebt seit Dezember 2021 in einer Institution, wo er von der Spitex gepflegt wird. Der Unfallversicherer sprach ihm mit Verfügung vom 11. Oktober 2022 monatliche Leistungen für Hilfe und Pflege zu Hause zu; das kantonale Gericht erhöhte diese auf CHF 7'455.26. Der Unfallversicherer beantragt vor Bundesgericht eine Reduktion auf CHF 7'288.50. Das Bundesgericht weist die Beschwerde ab.

Das Bundesgericht erinnert daran, dass die Empfehlungen der Ad-hoc-Kommission Schaden UVG für die Gerichte nicht verbindlich sind und ohne triftigen Grund abgelehnt werden dürfen, wenn sie die gesetzlichen Ansprüche zu eng fassen (E. 4.2.5). Der Begriff der medizinischen Pflege im Sinne von Art. 18 Abs. 1 UVV umfasst nicht nur die in Art. 7 Abs. 2 lit. b KLV abschliessend aufgeführten Verrichtungen, sondern auch andere medizinisch indizierte Vorkehren, die der Aufrechterhaltung des Gesundheitszustands oder der Verhinderung einer wesentlichen Verschlechterung dienen (E. 4.2.2). Eine ärztliche Anordnung ist nicht in einem streng formellen Sinn erforderlich; es genügt, dass die medizinische Indikation aus den Akten hervorgeht (E. 4.2.4).

Im konkreten Fall sind die strittigen Massnahmen medizinisch indiziert: Die Dekubitusprophylaxe, die Lagerung zur Entlastung der Haut, das Anlegen von Kompressionsstrümpfen sowie das Schneiden der Fingernägel dienen dazu, schwerwiegende Haut- und Gewebeschäden zu verhindern und den Gesundheitszustand zu erhalten. Die Vorinstanz hat diese Leistungen daher zu Recht als medizinische Pflege im Sinne von Art. 18 Abs. 1 UVV qualifiziert und mit dem höheren Stundenansatz entschädigt. Die Beschwerde des Unfallversicherers wird abgewiesen.

Fünfer-Entscheid.

*Verification:* considerations cited ['4.2.5', '4.2.2', '4.2.4'] (not in judgement: []); articles ['Art. 18 UVV', 'Art. 7 KLV']; outcome stated `rejected` vs dispositive `rejected`; few-shots ['8C_241/2025', '8C_275/2025', '8C_535/2024', '8C_185/2025']


### FR (329 words ours vs 397 human; ROUGE-L 0.25, chrF 48.4)

**Suva (human)**

La SWICA a accordé un montant mensuel de CHF 3091,39 pour l’aide et les soins à domicile à un tétraplégique résidant dans une institution et recevant des soins à domicile. Le tribunal cantonal a porté cette prestation à CHF 7455,26 (CHF 3340,76 selon l’art. 18 al. 1 OLAA et CHF 4114,50 selon l’art. 18 al. 2 let. b OLAA). Avec recours en matière de droit public, la SWICA, en se référant à la recommandation de la Commission ad hoc sinistres LAA n° 01/2022 «Aide et soins à domicile» , a demandé d’accorder à l’assuré un montant total de CHF 7288,50 (CHF 1672,15 selon l’art. 18 al. 1 OLAA et CHF 5616,35 selon l’art. 18 al. 2 let. b OLAA).

Seule était en litige la question de savoir si les positions de prestations «Mesures préventives d’escarres (10616)», «Placement du patient (10501)», «Bas de compression (10115)» et «Couper les ongles (10108)» devaient être qualifiées de soins médicaux au sens de l’art. 18 al. 1 OLAA (avec un taux horaire de CHF 99,96) ou d’aide non-médicale au sens de l’art. 18 al. 2 let. b OLAA (avec un taux horaire de CHF 90.–).

Les recommandations de la Commission ad hoc sinistres LAA revêtent une certaine importance pour l’égalité devant la loi, mais ne sont pas contraignantes pour le Tribunal fédéral et ne doivent pas limiter un droit au-delà du cadre de la loi et de l’ordonnance. Une bonne raison justifiait en l’occurrence une s’écarter de la recommandation.

Les mesures que les différents assureurs sociaux sont tenus de prendre en charge par la brochure «soins à domicile» et l’étendue de leur prise en charge sont fonction des bases spécifiques, raison pour laquelle l’assureur-accidents est aussi tenu de prendre en charge des mesures de traitement (à titre exceptionnel, soins de base accessoires compris) qui ne sont pas énumérées à l’art. 7 al. 2 let. b OPAS. En vertu de l’art. 21 al. 1 let. d LAA, l’assureur-accidents doit aussi prendre en charge les soins nécessaires pour préserver l’état de santé de l’assuré. Pour pouvoir parler de soins médicaux, il faut qu’elle soit prescrite par le médecin ou au moins que la mesure soit médicalement indiquée selon l’état du dossier. Le Tribunal fédéral a qualifié les quatre mesures de médicalement indiquées et confirmé le jugement cantonal.

Il était incontesté que ces prestations sont versées en dehors de l’allocation pour impotent.

Décision à cinq

**Ours**

SWICA Versicherungen AG recourt contre un arrêt du Tribunal cantonal du canton de Soleure qui a augmenté le montant des prestations pour aide et soins à domicile allouées à un assuré tétraplégique. Le litige porte sur la qualification juridique de plusieurs prestations de soins : la prévention des escarres, la positionnement au lit, le port de bas de contention et la coupe des ongles. L'assureur-accidents soutient que ces mesures relèvent de l'aide non médicale au sens de l'art. 18 al. 2 let. b OLAA, tandis que l'instance cantonale les a qualifiées de soins médicaux au sens de l'art. 18 al. 1 OLAA.

Le Tribunal fédéral rappelle que les recommandations de l'Ad-hoc-Kommission Schaden LAA ne lient pas le juge et peuvent être écartées sans motif pertinent lorsqu'elles restreignent excessivement les droits prévus par la loi (consid. 4.2.5). Il précise que la notion de soins médicaux à domicile au sens de l'art. 18 al. 1 OLAA ne se limite pas aux prestations exhaustivement énumérées à l'art. 7 al. 2 let. b OPAS, mais englobe également les mesures médicalement indiquées nécessaires pour maintenir l'état de santé ou prévenir une aggravation significative (consid. 4.2.2). Par ailleurs, l'exigence d'une ordonnance médicale n'est pas à comprendre de manière strictement formelle ; il suffit que l'indication médicale des soins découle des pièces du dossier (consid. 4.2.4).

En l'espèce, les juges fédéraux confirment l'appréciation de la juridiction cantonale. La prévention des escarres, le positionnement au lit pour soulager la peau, le port de bas de contention en raison d'œdèmes et la coupe fréquente des ongles pour éviter des blessures sont tous médicalement indiqués pour prévenir des lésions cutanées graves et préserver la santé de l'assuré (consid. 4.3.1 à 4.3.4). Le fait que certaines de ces mesures soient également mentionnées dans la liste de la prestation de base de l'assurance-maladie ne suffit pas à les exclure de la prise en charge par l'assurance-accidents lorsque leur exécution est médicalement nécessaire.

Le recours de l'assureur-accidents est rejeté.

Décision à cinq.

*Verification:* considerations cited ['4.2.5', '4.2.2', '4.2.4', '4.3.1', '4.3.4'] (not in judgement: []); articles ['art. 18 OLAA', 'art. 7 OPAS']; outcome stated `rejected` vs dispositive `rejected`; few-shots ['8C_351/2025', '8C_314/2025', '8C_178/2025', '8C_508/2025']


## 8C_348/2025 (Assurance-accidents (lien de causalité; traumatisme cranio-cérébral); judgement in fr; dispositive: admitted; human author Frei Thomas (FRT))

*Our case note:* principles at consid. ['6.2', '7.1', '7.2'], application at ['7.2.1']; reference check {'confirmed': ['6.2', '7.1', '7.2', '7.2.1'], 'reanchored': [], 'dropped': [], 'unchecked': []}


### DE (162 words ours vs 202 human; ROUGE-L 0.18, chrF 40.2)

**Suva (human)**

Nach zwei Unfällen besteht mit überwiegender Wahrscheinlichkeit ein Schädel-Hirn-Trauma oder ein ähnliches Trauma. Die Frage, ob die von der Rechtsprechung für den Fall psychischer Störungen nach einem Unfall entwickelten objektiven Kriterien anzuwenden sind, kann offen bleiben. Die Prüfung auf der Grundlage der Kriterien, die für Schleudertraumata entwickelt wurden, welche die für die Versicherten im allgemeinen günstigster sind, führt in Bezug auf die beiden Unfälle zu der Negation des adäquaten Kausalzusammenhangs.

Nach zwei oder mehreren Unfällen ist grundsätzlich das Vorhandensein eines adäquaten Kausalzusammenhangs im Hinblick auf jeden einzelnen Unfall zu prüfen. Es ist jedoch nicht ausgeschlossen, dass aufeinanderfolgende Verletzungen desselben Körperteils bei der Prüfung der Kriterien berücksichtigt werden, wenn die Folgen der verschiedenen Ereignisse im Hinblick auf die schmerzhafte Symptomatik und/oder die Arbeitsunfähigkeit nicht voneinander unterschieden werden können. Eine Gesamtbeurteilung der Umstände ist aber nur dann vorzunehmen, wenn die Art des zu prüfenden Kriteriums dies zulässt.

Die Beschwerden des Versicherten stehen im Gegensatz zu den im Alltag beobachteten guten Fähigkeiten. Letztlich reichen die beiden Kriterien allein nicht aus, um einen adäquaten Kausalitätszusammenhang anzuerkennen, selbst wenn das Kriterium der Intensität des Schmerzes und jenes der Schwere oder der besonderen Art der Verletzung bestätigt wird.

Die Beschwerde der Suva wird gutgeheissen und der Einspracheentscheid bestätigt.

**Ours**

Die Suva hatte ihre Leistungen per 28. Februar 2022 eingestellt, nachdem sie einen natürlichen Kausalzusammenhang zwischen den Unfällen von 2016 und den persistierenden Beschwerden verneint hatte. Das kantonale Gericht hatte die Sache zur weiteren Abklärung zurückgewiesen.

Das Bundesgericht (E. 6.2) erinnert daran, dass bei einem leichten traumatisme cranio-cérébral die Adäquanz nach den Kriterien für psychische Störungen zu prüfen ist und nicht nach den speziellen Regeln für «coup du lapin», analoge Verletzungen oder cranio-cérébraux. Es präzisiert zudem (E. 7.1), dass bei mehreren Unfällen mit unterschiedlichen Körperregionen die Adäquanz für jeden Unfall einzeln zu beurteilen ist und nicht die Ereignisse addiert werden dürfen.

Im konkreten Fall stuft das Bundesgericht beide Unfälle als mittelschwer ein und prüft die sieben Kriterien. Es verneint das Kriterium der besonders dramatischen oder eindrücklichen Begleitumstände (E. 7.2.1), erkennt keine besonders ausgeprägte Intensität der Schmerzen (E. 7.2.3) und verneint die übrigen Kriterien (E. 7.2.4). Da kein Kriterium erfüllt ist, fehlt es an einem adäquaten Kausalzusammenhang.

Die Beschwerde der Suva wird gutgeheissen.

*Verification:* considerations cited ['6.2', '7.1', '7.2.1', '7.2.3', '7.2.4'] (not in judgement: []); articles []; outcome stated `admitted` vs dispositive `admitted`; few-shots ['8C_498/2024', '8C_78/2025', '8C_275/2025', '8C_531/2025']


### FR (324 words ours vs 275 human; ROUGE-L 0.22, chrF 54.5)

**Suva (human)**

Après deux accidents est constaté de la vraisemblance prépondérante un traumatisme cranio-cérébral ou un traumatisme analogue. La question de savoir s’l y a lieu d'appliquer les critères objectifs développés par la jurisprudence en cas de troubles psychiques consécutifs à un accident peut demeurer ouverte. En effet, l'examen sur la base des critères développés pour les cas de traumatisme de type « coup du lapin » à la colonne cervicale, qui constituent la variante jurisprudentielle généralement la plus favorable aux assurés, conduit, s'agissant des deux accidents, à la négation du lien de causalité adéquate.

À la suite de deux ou plusieurs accidents l'existence d'un lien de causalité adéquate doit en principe être examinée en regard de chaque accident considéré séparément. Il n'a cependant pas écarté qu'il soit tenu compte de la survenance d'atteintes successives à une même partie du corps dans l'examen des critères jurisprudentiels lorsque les conséquences des différents événements ne peuvent pas être distinguées les unes des autres sur le plan des symptômes douloureux et/ou de l'incapacité de travail. Mais il s'agit de procéder à une appréciation globale des circonstances seulement si la nature du critère à considérer le permet.

Les plaintes de l’assuré contrastent avec les bonnes capacités observées au quotidien. En fin de compte, même en confirmant les critères de l'intensité des douleurs et celui de la gravité ou la nature particulière des lésions, sans toutefois que l'un ou l'autre ne se soit manifesté de façon particulièrement marquante au sens de la jurisprudence, ces deux critères ne suffisent pas à eux seuls à admettre le lien de causalité adéquate.

Le recours de la Suva est admis et la décision sur opposition confirmée.

**Ours**

L'assuré, assuré contre les accidents auprès de la Suva, a été victime de deux accidents en 2016 : le 9 février, un fauteuil de terrasse l'a heurté dans le dos, causant des cervicalgies post-traumatiques avec vertiges et acouphène ; le 22 juillet, il a chuté dans un escalier après avoir glissé, entraînant une commotion cérébrale et des troubles de l'épaule droite. La Suva a mis fin aux prestations au 28 février 2022, décision confirmée sur opposition puis annulée par le tribunal cantonal qui a renvoyé la cause pour instruction complémentaire. Le Tribunal fédéral admet le recours de la Suva et confirme la décision sur opposition.

Le Tribunal fédéral rappelle que, en présence d'un traumatisme cranio-cérébral léger, l'examen du lien de causalité adéquate s'effectue selon les critères applicables en cas d'affection psychique additionnelle à une atteinte à la santé physique (consid. 6.2). Il précise que, même en cas de plusieurs accidents, l'existence d'un lien de causalité adéquate doit être examinée séparément pour chaque événement, sans additionner les faits, mais en appréciant globalement les critères si leur nature le permet (consid. 7.1). Pour des accidents de gravité moyenne, un cumul de trois critères sur sept est requis, ou un critère particulièrement marqué (consid. 7.2).

En l'espèce, les deux accidents sont classés dans la catégorie des accidents de gravité moyenne, respectivement moyenne à la limite des accidents de peu de gravité. Aucun critère jurisprudentiel n'est rempli de manière particulièrement marquante : les circonstances des accidents ne sont pas particulièrement dramatiques ou impressionnantes (consid. 7.2.1). Le critère de l'intensité des douleurs, bien que partiellement admis pour les vertiges, ne l'est pas de manière marquée, les douleurs n'ayant pas été continues sans interruption notable et l'impact sur la vie quotidienne n'étant pas suffisant au regard des éléments au dossier (consid. 7.2.3). Les autres critères (traitement médical spécifique et pénible, erreurs médicales, complications importantes, importance de l'incapacité de travail) ne sont pas réalisés.

Le recours de la Suva est admis.

*Verification:* considerations cited ['6.2', '7.1', '7.2', '7.2.1', '7.2.3'] (not in judgement: []); articles []; outcome stated `admitted` vs dispositive `admitted`; few-shots ['8C_72/2025', '8C_356/2025', '8C_334/2025', '8C_62/2025']


## 8C_366/2024 (Unfallversicherung; judgement in de; dispositive: rejected; human author Frei Thomas (FRT))

*Our case note:* principles at consid. ['3.2', '4.2'], application at ['4.3', '3.1']; reference check {'confirmed': ['3.2', '4.2', '4.3'], 'reanchored': [{'from': '4.4', 'to': '3.1', 'support_from': 0.09, 'support_to': 0.36}], 'dropped': [], 'unchecked': []}


### DE (208 words ours vs 53 human; ROUGE-L 0.10, chrF 33.1)

**Suva (human)**

Bei Verletzung eines durch körpereigenes Transplantat (Semitendinonussehne) ersetzten Kreuzbandes kommt eine Anerkennung als Bandläsion nach Art. 6 Abs. 2 Bst. g UVG grundsätzlich in Frage.

In casu wird keine konkret erhöhte Abnutzung der Kreuzband-Plastik nachgewiesen. Es verbietet sich, allein aus dem Fehlen eines Unfallereignisses zu schliessen, der Gesundheitsschaden sei vorwiegend auf Abnutzung zurückzuführen.

**Ours**

Der Versicherte erlitt am 22. September 2021 eine Kreuzbandverletzung, woraufhin am 31. Januar 2022 eine VKB-Plastik erfolgte. Am 21. März 2023 riss die VKB-Plastik erneut, als er beim Fussball sein Gewicht auffing. Der Unfallversicherer verneinte seine Leistungspflicht, da kein Unfall vorliege und die Verletzung vorwiegend auf Abnützung zurückzuführen sei. Das kantonale Gericht verpflichtete den Unfallversicherer zur Leistungserbringung; das Bundesgericht bestätigte dieses Urteil.

Das Bundesgericht hält fest, dass die Unfallversicherung ihre Leistungen nach Art. 6 Abs. 2 UVG auch bei unfallähnlichen Körperschädigungen erbringt, sofern diese nicht vorwiegend auf Abnützung oder Erkrankung zurückzuführen sind (E. 3.2). Es obliegt nicht der Sozialversicherungsgerichtsbarkeit, medizinisch-wissenschaftliche Kontroversen zu entscheiden, sondern die Leistungsansprüche anhand der konkreten Verhältnisse und medizinischen Lehrmeinungen zu prüfen (E. 4.2). Für die Leistungspflicht ist nicht entscheidend, ob die VKB-Plastik medizinisch sinnvoll war oder ob die erneute Ruptur ohne den ersten Unfall eingetreten wäre.

Im konkreten Fall gelang dem Unfallversicherer der Entlastungsbeweis nicht. Seine Vertrauensärzte argumentierten, ein gesundes Kreuzband würde bei einem Fussballspiel nicht reissen, und schlossen daraus auf eine vorwiegend abnützungsbedingte Ursache. Das Bundesgericht erachtete dies als unzureichend, da eine unfallähnliche Körperschädigung gerade kein Unfallereignis voraussetzt und keine Erkrankung geltend gemacht wurde (E. 4.3). Da keine überwiegend abnützungsbedingte Ursache erstellt ist, bleibt die Leistungspflicht bestehen.

Die Beschwerde des Unfallversicherers wird abgewiesen.

*Verification:* considerations cited ['3.2', '4.2', '4.3'] (not in judgement: []); articles ['Art. 6 UVG']; outcome stated `rejected` vs dispositive `rejected`; few-shots ['8C_78/2025', '8C_626/2024', '8C_275/2025', '8C_351/2025']


### FR (297 words ours vs 81 human; ROUGE-L 0.20, chrF 37.6)

**Suva (human)**

En cas de lésion d’un ligament croisé remplacé par un greffon autologue (tendon semitendinosus), une reconnaissance en tant que lésion de ligament au sens de l’art. 6 al. 2 let. g LAA entre en principe en considération.

Dans le cas concret, aucune usure accrue de la plastie du ligament croisé antérieur n’est mise en évidence. Il est interdit de conclure uniquement sur la base de l’absence d’un événement accidentel que l’atteinte à la santé est due de manière prépondérante à l’usure.

**Ours**

L'assuré, initialement assuré auprès d'Assura, s'est blessé au genou droit le 22 septembre 2021, ce qui a nécessité une plastie du ligament croisé antérieur le 31 janvier 2022. Par la suite, assuré auprès de l'assureur-accidents AXA, il a subi une nouvelle rupture de cette plastie le 21 mars 2023 lors d'un match de football. L'assureur-accidents a refusé ses prestations, estimant que l'événement ne constituait pas un accident et que la lésion était due à l'usure. Le tribunal cantonal a admis le recours de l'assuré et ordonné la prise en charge des prestations, décision confirmée par le Tribunal fédéral.

Le Tribunal fédéral rappelle que l'assurance-accidents doit prendre en charge les lésions corporelles assimilées à un accident au sens de l'art. 6 al. 2 let. g LAA, sauf si elles sont dues de manière prépondérante à l'usure ou à une maladie (consid. 3.2). Il précise que la question de savoir si la plastie du ligament croisé antérieur était médicalement indiquée ou si l'accident initial a causé la nouvelle lésion n'est pas déterminante pour l'issue du litige (consid. 4.2). Pour se libérer de son obligation de prester, l'assureur-accidents doit apporter la preuve que la lésion est due de manière prépondérante à l'usure ou à une maladie.

En l'espèce, les médecins-conseils de l'assureur-accidents ont soutenu que la rupture était due à l'usure, arguant qu'un ligament croisé antérieur sain ne se rompt pas lors d'un match de football. Le Tribunal fédéral rejette cet argument, car une lésion assimilée à un accident ne suppose pas un accident au sens strict du terme. De plus, l'absence d'un accident ne suffit pas à démontrer une origine usuelle de la lésion. Aucune maladie n'ayant été invoquée ni établie, l'assureur-accidents n'a pas réussi à apporter la preuve libératoire requise (consid. 4.3).

Le recours de l'assureur-accidents est rejeté.

*Verification:* considerations cited ['3.2', '4.2', '4.3'] (not in judgement: []); articles ['art. 6 LAA']; outcome stated `rejected` vs dispositive `rejected`; few-shots ['8C_351/2025', '8C_184/2025', '8C_72/2025', '8C_348/2025']
