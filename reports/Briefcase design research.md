# Briefcase earns trust by proving every sentence

Briefcase wins over Suva's legal expert if every score and every summary sentence points to the exact passage in the ruling that supports it, and if the whole flow fits on seven plain screens: inbox, ruling, summary, edit and approve, publish, a "nothing missed" check and a relevance profile. The stakes come from the data. Q2 2026 holds **2,011 rulings**, and in the two previous quarters Suva kept only **58 of 3,935 (1.5%)**, all from chambers 8C and 9C ([local index](file:///Users/saif/Work/suva/data/q2-2026/index.jsonl)). Purpose-built legal AI tools still hallucinate **17 to 33%** of the time, often by citing a real source that does not support the claim ([Stanford RegLab](https://reglab.stanford.edu/publications/hallucination-free-assessing-the-reliability-of-leading-ai-legal-research-tools/)), and Suva already tried Copilot and found it "not nearly good enough" ([workshop](file:///Users/saif/Work/suva/suva_workshop_transcribed.txt)). The answer is sentence-level evidence shown inline, an amber flag on any sentence Briefcase cannot match to the ruling, summaries in Suva's own two house styles, and UI copy of one to three words per label. The look should borrow the winners' *methods*, not their signatures: a briefcase mascot drawn with a real pen or built as a genuinely low-poly model, a script-generated wordmark, and hand-drawn touches only on the frame and the evidence highlighters, never on the legal text or the numbers. The sprintd judges already know the bantender and Vampère look, so a copy of either will read as derivative ([playbook teardown](file:///Users/saif/Work/hackathon-playbook/teardown/ANALYSIS.md)).

## The scoring rewards recall at the bottom and polish at the top

Three judges look at Briefcase, and each one reads a different part of the screen. Recall and F2 score the full Q2 case-number list. F2 weights recall above precision, so the borderline band matters more than a clean-looking short list. The legal expert reads only our **top 3 to 5 summaries by our own score**: "we stick to relevance score … the highest relevance, three or five" ([workshop 00:26:43](file:///Users/saif/Work/suva/suva_workshop_transcribed.txt)). So the ranking decides which summaries get judged, and the top of the list has to hold clear accident-insurance cases whose summaries the team has checked hardest. The same expert also judges usability: "she will also say, 'This is very good to work with. This is not so good.'" ([workshop 00:17:27](file:///Users/saif/Work/suva/suva_workshop_transcribed.txt)).

The data sets the shape of the inbox. Of Q2's 2,011 rulings, **62 are accident insurance (all 8C) and 127 invalidity insurance**, so about 190 are realistic candidates ([local Q2 index](file:///Users/saif/Work/suva/data/q2-2026/index.jsonl)). If the Q4/Q1 rates hold (**45% of accident-insurance rulings relevant, 8% of invalidity rulings**), expect roughly 30 to 45 relevant rulings, so the inbox should show the top 30 to 50 and collapse the rest behind a count ([local index analysis](file:///Users/saif/Work/suva/data/train/index.jsonl)). One trap matters for the "why" panel: whether Suva is a party barely predicts relevance (**46% with Suva, 47% with another insurer**), and only **4 of 58** relevant rulings were starred. A reason built on a single signal will look naive to the expert, so every score needs several visible signals ([local decisions](file:///Users/saif/Work/suva/data/train/decisions/)).

The case owner's must-haves are short and concrete. Lawyers must see and scroll the original ruling, see a 0 to 100 score sorted "99 on top, and then 97, 96", read the reason, and get both a German and a French summary that is "not just a translation". A "summarize" button must work on rulings scored around 50, and the case number must always be visible "because we build in the back a matching application" ([workshop 00:04:33 to 00:09:40](file:///Users/saif/Work/suva/suva_workshop_transcribed.txt)). The bonus asks for lawyers to "redefine the relevance", "customize the summaries", and for the system to "learn from their changes" ([workshop 00:13:24](file:///Users/saif/Work/suva/suva_workshop_transcribed.txt)). The users are "all very experienced" accident-insurance lawyers, some bilingual, who screen rulings as a job of its own and not for a live case ([workshop 00:27:53](file:///Users/saif/Work/suva/suva_workshop_transcribed.txt)). The honest pitch is about reading time, not speed of publishing: Suva already posts summaries a median **6 days after publication** on bger.ch ([local xlsx](file:///Users/saif/Work/suva/judgements/BG_Urteile_2025_Q4_2026_Q1.xlsx)). The time goes into reading about 2,000 rulings to find the few that count.

## Seven screens carry one ruling from crawl to SharePoint

The flow mirrors how the workshop described lawyers' reading: "they read the facts, they find the legal issue, they follow the reasoning, they extract the key statements, and they judge the relevance" ([workshop 00:02:08](file:///Users/saif/Work/suva/suva_workshop_transcribed.txt)). The first real screen is the working tool, not a marketing hero, because a centred hero with a pill badge and a three-card grid is the most-cited mark of AI-built sites ([Anti AI slop ban list](https://github.com/Laith0003/ux-skill/wiki/Anti-AI-slop-ban-list)). The top navigation has three items (Eingang, Prüfen, Profil). Ruling, summary and publish are drill-downs from a row. The UI chrome is German by default with a DE | FR switch in the header. Both summaries are always shown whatever the UI language, because "we have French lawyers, and we have German lawyers. We need both" ([workshop 00:09:10](file:///Users/saif/Work/suva/suva_workshop_transcribed.txt)).

| # | Screen | Job | One primary action | Mascot |
|---|---|---|---|---|
| 0 | Intro | Brand moment, under 2 s, skippable | none (auto) | hello pose, then logo flies to header |
| 1 | Eingang (inbox) | Ranked triage of the quarter | open a row | reading pose only while loading or empty |
| 2 | Urteil (ruling) | Original text plus "why this score" | mark relevant / not relevant | none |
| 3 | Zusammenfassung (summary) | Ruling, DE and FR side by side, each sentence sourced | approve | none |
| 4 | Bearbeiten (edit, a state of 3) | Tracked changes, approve per language | approve | small "found it" pose on approve |
| 5 | Veröffentlichen (publish) | SharePoint preview and export | publish | found-it pose on done |
| 6 | Prüfen (check) | Cutoff, recall on history, spot-check discard pile | run spot-check | none |
| 7 | Profil (profile) | Edit relevance criteria, live re-rank | save profile | none |

Placeholders in braces are filled from real runs. Never ship a mock number. The counts, case numbers and short titles below are real Q2 2026 data ([local Q2 index](file:///Users/saif/Work/suva/data/q2-2026/index.jsonl)). The score "92" and the evidence lines shown for 8C_137/2025 only illustrate the format. They are not model output.

### Screen 0: a two-second intro that ends in the tool

bantender centred its mascot over "bantender × Equans", then flew the logo into the top-left header ([bantender Landing.tsx](https://github.com/M4tteoo/bantender)). Briefcase can use the same choreography because it is cheap and makes the partnership clear, but it should last under two seconds and skip on click. Show "Briefcase × Suva" as two separate logos with a "×". Never use Suva's logo styling as if this were an official Suva product ([logo notes](https://github.com/M4tteoo/bantender)).

| Element | DE | FR |
|---|---|---|
| Lockup | Briefcase × Suva | Briefcase × Suva |
| Status line | 2'011 Urteile gelesen. | 2'011 arrêts lus. |

### Screen 1: the inbox reads like the bger.ch daily list, ranked

Lawyers know the bger.ch list: decision date, case number, subject area, short title, and a star for "zur Publikation vorgesehen" ([saved bger.ch page](file:///Users/saif/Work/suva/data/train/raw/news/2025-07-01.html)). Keep that dense, text-first row and add what Thomas Bauer sketched: "the relevance score, and then … the court ruling. You have a date, and … you reason why this was relevant" ([workshop 00:13:00](file:///Users/saif/Work/suva/suva_workshop_transcribed.txt)). Group rows into three bands with counts, following Everlaw and Relativity's ranked review with a visible cutoff ([Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)). Show the decision date and the publication date side by side: the quarter is defined by publication on bger.ch, but Suva's own list groups by decision date, and **11 of 58** listed rulings were only published the following April ([local xlsx vs index](file:///Users/saif/Work/suva/data/train/index.jsonl)). 8C_802/2023 is on the Q1 list and in the Q2 index, so a "Schon auf Q1-Liste" chip prevents double work. Every row gets a "Zusammenfassen" button, including rows scored around 50, as the case owner asked. Rejecting must cost one key, the same as accepting, because explanations make people accept AI output "regardless of its correctness" ([Bansal et al., CHI 2021](https://arxiv.org/abs/2006.14779)).

| Element | DE | FR |
|---|---|---|
| Title | Q2 2026 | T2 2026 |
| Period | 1. April bis 30. Juni 2026 | 1er avril au 30 juin 2026 |
| Count line | 2'011 Urteile · {n} relevant · {m} Grenzfälle | 2'011 arrêts · {n} pertinents · {m} cas limites |
| Band 1 | Relevant | Pertinents |
| Band 2 | Grenzfall: bitte entscheiden | Cas limite : à trancher |
| Band 3 (collapsed) | Nicht relevant. {k} ausgeblendet. Anzeigen | Non pertinents. {k} masqués. Afficher |
| Row example | 92 · 8C_137/2025 · Entscheid {Datum} · publiziert {Datum} · ★ · FR | 92 · 8C_137/2025 · décision {date} · publié {date} · ★ · FR |
| Short title (real) | Assurance-accidents (rente d'invalidité, indemnité pour atteinte à l'intégrité) | same, shown in the ruling's language |
| Reason chips | Suva Partei · Anderer UV-Versicherer · Unfallversicherung · ★ Publikation · Fünferbesetzung · Thema: Kausalzusammenhang · Schon auf Q1-Liste | Suva partie · Autre assureur LAA · Assurance-accidents · ★ publication · Cinq juges · Thème : causalité · Déjà sur la liste T1 |
| Row action | Zusammenfassen | Résumer |
| Header action | Liste kopieren | Copier la liste |
| Keys | J/K wechseln · Y relevant · N nicht relevant | J/K naviguer · Y pertinent · N non pertinent |
| Loading | {x} von 2'011 gelesen | {x} sur 2'011 lus |
| Empty | Keine Urteile für Q2 2026 gefunden. Zeitraum ändern? | Aucun arrêt pour T2 2026. Changer la période ? |
| Empty band | Keine Grenzfälle. | Aucun cas limite. |

"Liste kopieren" copies the canonical case numbers ("8C_691/2024, 9C_612/2025" format), which is the Recall/F2 deliverable. The canonical format matters because Suva's own list contains a typo ("BGer-Urteil 458/2025" for 8C_458/2025) ([local xlsx](file:///Users/saif/Work/suva/judgements/BG_Urteile_2025_Q4_2026_Q1.xlsx)).

### Screen 2: the ruling with its evidence highlighted

Every BGer ruling has the same four blocks (header, Sachverhalt/Faits, Erwägungen/Considérants with numbered E., Dispositiv), and the crawled JSON already splits them into `header`, `facts`, `considerations` and `dispositive` ([local decisions](file:///Users/saif/Work/suva/data/train/decisions/)). So the reader gets a table of contents and an E. jump list almost for free. The original exists only in its procedural language (Q2 has **34 DE, 28 FR, 2 IT** accident-insurance rulings), so label it and never translate it ([local Q2 index](file:///Users/saif/Work/suva/data/q2-2026/index.jsonl)). The right-hand panel answers "why this score" with evidence, not with a reasoning trace, since step-by-step displays are "often rationalizations generated after the fact" ([NN/g](https://www.nngroup.com/articles/explainable-ai/)). It shows three kinds of evidence. First, quoted passages per matched criterion, each linked to a highlighted passage in the text. Second, the most similar past ruling Suva marked relevant, because example-based explanations improved decisions while keyword-style explanations "increased their overreliance" ([Chen et al., CSCW 2023](https://arxiv.org/abs/2301.07255)). Third, one counter-argument, the way vLex adds "Exceptions and Legal Caveats" to every memo ([vLex](https://vlex.com/news/fact-check-ai-vincent)). When the nearest past example is far away, say so, following Everlaw's "coverage" idea.

| Element | DE | FR |
|---|---|---|
| Header | 8C_137/2025 · IVe Cour de droit public · FR · ★ | same (ruling's own labels) |
| Contents | Sachverhalt · Erwägungen · Dispositiv | Faits · Considérants · Dispositif |
| Panel title | Warum 92? | Pourquoi 92 ? |
| Score helper | Der Wert misst Wahrscheinlichkeit, nicht Wichtigkeit. | La note mesure une probabilité, pas une importance. |
| Evidence line | Suva ist Beschwerdeführerin. (Kopf) | La Suva est recourante. (en-tête) |
| Evidence line | Thema: Integritätsentschädigung (E. 4) | Thème : indemnité pour atteinte à l'intégrité (consid. 4) |
| Example | Ähnlich: {Fall}, von Suva erfasst. | Similaire : {arrêt}, retenu par la Suva. |
| Counterpoint | Dagegen spricht: {ein Satz}. | Contre : {une phrase}. |
| Coverage flag | Wenige Vergleichsfälle. Selbst prüfen. | Peu de cas comparables. À vérifier. |
| Decide | Relevant · Nicht relevant | Pertinent · Non pertinent |
| Reject reasons | Nur Verfahren · Kein UVG-Bezug · Schon erfasst | Procédure seulement · Sans lien LAA · Déjà traité |
| Primary | Zusammenfassung öffnen | Ouvrir le résumé |
| Link out | Auf bger.ch öffnen | Ouvrir sur bger.ch |
| Error | Volltext fehlt. Auf entscheidsuche.ch öffnen. | Texte intégral manquant. Ouvrir sur entscheidsuche.ch. |

The score helper follows Everlaw's own wording that a higher score means higher *likelihood*, "not … more relevant" ([Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)). Show the score as a whole number from 0 to 100. Never use a decimal like "0.82", which appears in one of the research notes and contradicts the brief.

### Screens 3 and 4: three columns, every sentence sourced, edits kept

This is the screen that should win the demo. Put the ruling on the left and the DE and FR summaries next to it. Each summary sentence ends with a chip ("E. 4.2" or "consid. 4.2"). Hovering lights up the source passage in the ruling and the matching sentence in the other language. NetDocuments and GC AI ship the same hover-to-highlight pattern ([LawSites](https://www.lawnext.com/2026/08/netdocuments-adds-tabular-review-and-automatic-extraction-of-legal-authorities-to-its-platform.html); [GC AI](https://gc.ai/blog/legal-ai-tools)), and Swisslex promises "one click takes you to the cited passage" ([Swisslex](https://www.swisslex.ch/en/product/overview)). A Suva expert who knows Swisslex or Weblaw will expect this. Keep the quote visible without a click, because NN/g found "people rarely click citation links" yet trust anything that looks cited ([NN/g](https://www.nngroup.com/articles/explainable-ai/)). Briefcase checks every sentence's supporting quote against the ruling text with a deterministic string match. Any sentence that fails turns amber. Lexis uses the same logic: "a citation without a link means it could not be validated" ([AI Vortex on Lexis](https://www.aivortex.io/legal/guides/ai-hallucination-rate-legal-tools/)).

Editing works like Word suggestions. Spellbook shows accepted changes "as tracked changes under the lawyer's name" ([Spellbook](https://spellbook.com/learn/best-legal-ai-agent)). On approve, store the triple of ruling excerpt, AI draft and lawyer's final text, and feed it as a few-shot example on the next run. Show this with a chip the lawyer can open and prune. The research found no legal product that makes "it learns from your edit" this visible, so this is open ground. Each language gets its own approve button, and the approver and date are stamped on the record.

| Element | DE | FR |
|---|---|---|
| Title (auto, ruling language) | BGer-Urteil 8C_224/2025 vom 4. Dezember 2025 | Arrêt du TF 8C_137/2025 du {date} |
| Column heads | Urteil (FR) · Text DE · Text FR | Arrêt (FR) · Texte DE · Texte FR |
| Verify line | {n} von {m} Sätzen belegt | {n} phrases sur {m} étayées |
| Sentence chip | E. 4.2 | consid. 4.2 |
| Amber flag | Kein Beleg im Urteil. Bitte prüfen. | Aucun passage à l'appui. À vérifier. |
| Term hint | Integritätsentschädigung ↔ indemnité pour atteinte à l'intégrité | same |
| Length hint | {w} Wörter (üblich 100 bis 250) | {w} mots (usuel 100 à 250) |
| Generating | DE und FR werden geschrieben. | Rédaction DE et FR en cours. |
| Actions | Bearbeiten · Neu schreiben · Freigeben | Modifier · Réécrire · Valider |
| Change legend | Entwurf · Ihre Änderung | Brouillon · Votre modification |
| Approved | Freigegeben von {Name}, {Datum}. | Validé par {nom}, le {date}. |
| Learning chip | {n} Korrekturen berücksichtigt | {n} corrections prises en compte |
| Chip detail | Beispiel entfernen | Retirer l'exemple |

### Screen 5: publish into the SharePoint page Suva already uses

Suva's export target is one SharePoint page per ruling with exactly five fields: title, "Text DE", "Text FR", "Link zum Urteil" and "Autor", in plain paragraphs with no bullets or headings ([local Export_8C_129_2025.html](file:///Users/saif/Work/suva/judgements/Export_8C_129_2025.html)). The preview should reproduce that page, not invent a new format. Use the full bger.ch URL as the link, since Suva's own exports are inconsistent here. Add an "AI-assisted, reviewed by" line. In the Clio 2026 survey, **82%** of clients wanted to know when their lawyer uses AI, and **70%** trust a lawyer more who is open about it ([2Civility on Clio LTR 2026](https://www.2civility.org/lawyers-are-billing-more-time-as-ai-adoption-grows-according-to-2026-clio-legal-trends-report/)).

| Element | DE | FR |
|---|---|---|
| Fields | Titel · Text DE · Text FR · Link zum Urteil · Autor | Titre · Texte DE · Texte FR · Lien vers l'arrêt · Auteur |
| Disclosure | KI-gestützt, geprüft von {Name}. | Rédigé avec l'IA, vérifié par {nom}. |
| Primary | In SharePoint publizieren | Publier sur SharePoint |
| Secondary | Kopieren · .docx mit Änderungen | Copier · .docx avec modifications |
| Done | Veröffentlicht. Nächstes Urteil? | Publié. Arrêt suivant ? |

### Screen 6: prove nothing was missed

E-discovery solved "prove nothing was missed" years ago. Relativity samples the "discard pile" below the rank cutoff to estimate elusion and recall ([Relativity](https://help.relativity.com/Server2025/Content/Relativity/Active_Learning/Elusion_Test.htm)). Everlaw puts a draggable cutoff on a 0 to 100 histogram and moves the precision and recall line live ([Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)). Briefcase can show both with real numbers. The cutoff slider reports how many Q2 rulings it would show and the recall measured on the labelled Q4 2025 to Q1 2026 set. A "spot-check 20" button draws below-cutoff rulings for quick yes/no answers. The research found no case-law alerting product with this, which makes it a strong answer to a sceptical expert and a direct echo of the Recall/F2 metric. Avoid the word "Recall" in the lawyer-facing copy.

| Element | DE | FR |
|---|---|---|
| Title | Nichts übersehen? | Rien oublié ? |
| Slider | Schwelle {t} | Seuil {t} |
| Result line | Zeigt {n} Urteile. Gefunden: {r} % der Suva-Fälle (Q4 2025 bis Q1 2026). | Affiche {n} arrêts. Retrouvés : {r} % des cas Suva (T4 2025 à T1 2026). |
| Action | 20 Stichproben prüfen | Vérifier 20 échantillons |
| Stamp | {x} von 20 relevant. Geprüft von {Name}, {Datum}. | {x} sur 20 pertinents. Vérifié par {nom}, le {date}. |

### Screen 7: let lawyers redefine relevance

This is the "redefine the relevance" bonus. List the criteria in plain words, each with a toggle or weight and a positive and a negative example ruling. Re-rank the inbox live, and save the setup as a named profile, the way Swisslex saves "search contexts" ([Swisslex](https://www.swisslex.ch/en/product/overview)). Rejections with a reason chip from Screen 2 feed a "Konflikte" list of rulings where the lawyer overruled the model, following Everlaw's Conflicts queue.

| Element | DE | FR |
|---|---|---|
| Title | Relevanz-Profil | Profil de pertinence |
| Criteria | Suva ist Partei · Anderer UV-Versicherer ist Partei · Zur Publikation vorgesehen · Fünferbesetzung · Unfallversicherung · Invalidenversicherung · Nur Verfahrensfragen ausschliessen | Suva est partie · Autre assureur LAA partie · Publication prévue · Cinq juges · Assurance-accidents · Assurance-invalidité · Exclure la procédure seule |
| Live effect | {n} relevant, vorher {m} | {n} pertinents, avant {m} |
| Overrides | Konflikte ({k}) | Désaccords ({k}) |
| Save | Profil speichern | Enregistrer le profil |

## Summaries should blend Suva's two house styles

The hidden human summaries come from two styles. Thomas Frei wrote **37 of 55** examples, usually opening with the legal rule and almost never citing Erwägungen (1 of 37). Christophe Lüthi (14) and Rebeca Villa (3) run facts, then "Das Bundesgericht erinnert daran / Le TF rappelle", then "Im vorliegenden Fall / En l'espèce", with "(E. 3.1)" / "(consid. 3.1)" pinpoints in almost every summary ([local judgements](file:///Users/saif/Work/suva/judgements/)). The case owner asked for "the best part of all those summarizations" ([workshop 00:11:34](file:///Users/saif/Work/suva/suva_workshop_transcribed.txt)). So the generated text should open with one or two sentences of facts naming Suva or the insurer, state the rule in the present tense, apply it to the case, end with the outcome, and add "Fünfer-Entscheid, zur Publikation vorgesehen." / "Décision à cinq, prévue pour publication." when that applies. Keep the sentence-to-source links as UI chips, and put in-text pinpoints only on rule sentences in Lüthi's way. That keeps the text close to both styles. It is a judgment call, because we cannot see which style dominates the hidden set.

Length and form follow the 55 examples. The DE median is **179 words** (IQR 101 to 242) and FR runs about **19% longer** (median 226), in plain paragraphs, most often two or three, with no headings or bullets. Write "Suva" in both languages, even when the French ruling says "CNA", which appears in 0 FR summaries. Narrate facts in Präteritum / passé composé and state rules in the present tense. Use the established term pairs (adäquater Kausalzusammenhang ↔ causalité adéquate, Integritätsentschädigung ↔ indemnité pour atteinte à l'intégrité, Einspracheentscheid ↔ décision sur opposition) ([local judgements](file:///Users/saif/Work/suva/judgements/)). Two research notes conflict with this house style, and the house style wins. One note suggested fixed headings (Sachverhalt, Erwägungen, Ergebnis, Relevanz für Suva) and an outcome-first opening. Suva's examples have neither, and they carry no explicit "relevance for Suva" sentence. So the "why relevant" belongs in Screen 2, not inside the summary.

## Copy rules: three-word labels, twelve-word helpers, no "I"

Lawyers prefer plain language too. In MIT's follow-up study, more than 100 lawyers rated plain-English versions of legal documents higher in quality and no less enforceable ([MIT News](https://news.mit.edu/2023/new-study-lawyers-legalese-0529)). NN/g found that experts want concise text with familiar terms and leave pages full of "unfamiliar branded or invented terms". It recommends sentences of at most 15 to 20 words ([NN/g](https://www.nngroup.com/articles/plain-language-experts/)). GOV.UK asks writers to check any sentence over 25 words, use sentence case even in service names, write "and" instead of "&", and use "to" in ranges instead of dashes ([GOV.UK style guide](https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/style-guides/a-to-z-style-guide/)). For Briefcase, that becomes: labels of one to three words with the verb first, helper and empty-state text of one sentence of twelve words or fewer, summary sentences of twenty words or fewer, Swiss "ss", ranges with "bis" / "au", and exact legal terms left unexplained. Only Briefcase's own score gets an explanation.

The voice must stay factual and non-anthropomorphic. NN/g recommends "This answer is based on the following source" over "I thought about…" ([NN/g](https://www.nngroup.com/articles/explainable-ai/)), which is why the copy says "Gestützt auf E. 4.2" and never "Ich denke". The mascot follows the same rule, which marks a deliberate break from bantender's speech bubbles ("The usual?"). The briefcase shows state through its pose, and the caption next to it is a status line, not dialogue. Ban the vocabulary that signals generated text. Wikipedia's catalogue lists "delve", "pivotal", "robust", "leverage", "showcase", "landscape", copula dodges like "serves as", and "not just X, but Y" constructions ([Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)). GOV.UK adds "empower", "streamline", "transform" and "utilise". Run the same ban list as a post-filter on the Apertus summaries, and flag em dashes, "nicht nur … sondern auch" and "non seulement … mais aussi". The German and French ban words in the notes (nahtlos, innovativ, ganzheitlich, Mehrwert; révolutionnaire, sans faille, au cœur de) are the researchers' own suggestions, not a published list.

## The mascot is a briefcase, drawn with a real pen

bantender made its logo and bartender mascot with Gemini. The logo JPG still carries a Google C2PA manifest. Its hand-drawn UI feel came entirely from CSS and SVG: double-stroked `border-image` boxes, asymmetric radii such as `14px 9px 12px 8px / 8px 12px 9px 14px`, and static `feTurbulence` filters at displacement scale 2.4 to 3.5 on strokes and highlighters only. Body text stayed in a clean sans ([bantender repo](https://github.com/M4tteoo/bantender)). Vampère drew five wordmark options as SVG paths from a Python script, each with a one-line rationale tied to the pun. It built a 36-asset low-poly kit in headless Blender with triangle budgets and rendered a rigged character in 7 poses at identical framing, chosen in the app by state ([Vampère repo](https://github.com/M4tteoo/vampere)). Both look intentional because one idea runs through every asset, the palette has two or three colours, and assets are cropped and composited to sit flush in the UI.

The recommended route for Briefcase is hand-drawn, about **3 to 4 hours for one person**, because here the style carries meaning on the most important screens. bantender's marker highlighters used one colour per evidence level ([bantender index.css](https://github.com/M4tteoo/bantender)), and Briefcase needs exactly that in the ruling reader: a hand-drawn marker per matched criterion. The logo should reuse that marker. Set "briefcase" as a wordmark from a real typeface converted to paths, and draw a single rough marker swash under "brief", the summary being the point of the pun. The favicon is the briefcase silhouette with the same marker stripe: two colours, strokes of at least 2 px at 16 px, hand-tuned at 16, 32 and 180 px, and tested on white and on dark-grey inactive tabs ([Premium Favicon](https://www.premiumfavicon.com/blog/favicon-design-principles)). Generate three to five logo options by script, Vampère's way, put them on a contact sheet with one-line rationales, and pick in ten minutes. Draw the mascot with a brush pen in six pre-printed boxes, with the handle in the same spot each time (hello, reading, thinking, found-it, worried, holding a page). Photograph it, threshold it, and trace it with potrace (`magick in.jpg -colorspace gray -threshold 55% in.pbm`, then `potrace -s`). A real pen gives stroke irregularity that rough.js cannot fake ([potrace](https://potrace.sourceforge.net/)). A briefcase has no hands or face anatomy to get wrong, which removes the classic AI-image failures. Use one accent colour that is not indigo: Tailwind's `indigo-500` default is the origin of the "AI purple" look ([dev.to](https://dev.to/alanwest/why-every-ai-built-website-looks-the-same-blame-tailwinds-indigo-500-3h2p)). Check the accent against Suva's brand colours, which the research did not cover.

The low-poly route takes **4 to 6 hours** and suits a teammate comfortable with Blender. Model one `briefcase.py` with a bevelled body, a lid hinged at the back edge (the lid doubles as a mouth), a rod handle and brass clasps, within a budget of about **2,000 to 3,000 triangles** like Vampère's furniture ([Vampère build.py](https://github.com/M4tteoo/vampere)). Use 3 to 4 flat colours and either EEVEE toon shading or Vampère's matte clay look, never both. Define poses as a Python dict and render them to transparent PNGs. It is genuinely low-poly only if the facets show and the shading is flat. Glossy sheen, rim glow, a smooth "Pixar" render or baked golden light read as AI 3D ([OpenArt](https://openart.ai/blog/visual-cliches-that-scream-made-by-ai/)). Keep live three.js for one payoff at most, such as the lid opening as a summary slides out, with `frameloop="demand"` ([R3F docs](https://r3f.docs.pmnd.rs/advanced/scaling-performance)), since "heavy 3D crawls without a GPU" on a judge's laptop. If the team uses an image model at all, use it for mood boards only. The HackApertus rules restrict closed models at runtime but allow any tool during development, and the technical report must list every model used, dev and runtime ([HackApertus model requirements](https://hackapertus.notion.site/zurich-challenges-model-requirements)). Gemini images carry C2PA and SynthID marks ([Google](https://blog.google/innovation-and-ai/products/identifying-ai-generated-media-online/)), and the judges know the bantender story.

## Two minutes, one ruling from inbox to SharePoint

The legal-review research rates the side-by-side summary as the highest-value demo moment and the inbox and "nothing missed" panel as high. DE/FR review and export close the loop but impress less ([legal UI notes, citing Legora, Everlaw, NetDocuments](https://legora.com/product/tabular-review)). Record against the real Q2 run. Every number on screen must come from the data, and the recall figure must be the measured backtest, not a round guess. Round-number stats are themselves a slop tell ([Anti AI slop ban list](https://github.com/Laith0003/ux-skill/wiki/Anti-AI-slop-ban-list)).

| Time | Screen | On screen | Voice-over (short lines) |
|---|---|---|---|
| 0:00 to 0:08 | 0 Intro | Mascot hello, "Briefcase × Suva", logo flies to header | "Suva lawyers read every Federal Supreme Court ruling. By hand." |
| 0:08 to 0:22 | 1 Inbox | "2'011 Urteile" header, bands, top rows with scores and chips | "Q2 2026 had 2,011 rulings. Suva usually keeps about 1.5%. Briefcase ranks all of them from 0 to 100." |
| 0:22 to 0:40 | 2 Ruling | Click a chip, ruling jumps to the highlighted E., "Ähnlich" and "Dagegen spricht" lines | "Every score shows its evidence. The passage, the Erwägung, a similar past case." |
| 0:40 to 1:05 | 3 Summary | Ruling, DE and FR in three columns; hover sentences, sources light up; one amber sentence | "German and French, written separately. Hover a sentence and its source lights up. This one has no source, so it is flagged." |
| 1:05 to 1:20 | 4 Edit | Fix the amber sentence, tracked change, "Freigeben"; next ruling shows "1 Korrektur berücksichtigt" | "The lawyer fixes it and approves. The next summary uses that correction." |
| 1:20 to 1:32 | 1 Inbox | Row scored about 50, "Zusammenfassen" | "Scored low, but the lawyer disagrees? One click." |
| 1:32 to 1:48 | 6 Check | Histogram, drag cutoff, measured recall on Q4 2025 to Q1 2026, spot-check 20 | "Did we miss anything? On last quarters' rulings we found {r}% of Suva's cases. Spot-check the rest." |
| 1:48 to 2:00 | 5 Publish | SharePoint preview in Suva's five fields, end card | "Into SharePoint, as today. Built on Apertus, the Swiss open model." |

The 10-slide pitch should reuse these same screens as screenshots, so the jury sees one consistent product rather than a separate marketing look.

## Do and don't checklists

### Flow

| Do | Don't |
|---|---|
| Open on the working inbox, sorted 99, 97, 96 ([workshop](file:///Users/saif/Work/suva/suva_workshop_transcribed.txt)) | Open on a hero, a pill badge or a three-card feature grid |
| Show the case number first on every row and screen | Use internal ids or "Case #1234" |
| Show decision and publication dates side by side | Show only one date and confuse the quarter |
| Give every score several evidence lines with quotes | Explain a score with "Suva is a party" alone (46% vs 47% relevance) |
| Show the quoted passage inline, next to the claim ([NN/g](https://www.nngroup.com/articles/explainable-ai/)) | Put sources in a list at the bottom or behind a click |
| Flag unmatched summary sentences in amber | Show a global "87% confident" number |
| Show a similar past Suva ruling and one counterpoint ([Chen et al.](https://arxiv.org/abs/2301.07255)) | Show keyword weights or a "thinking" trace |
| Make reject as cheap as accept (Y/N), with reason chips | Hide the override behind a menu |
| Offer "Zusammenfassen" on every row, even scored 50 | Restrict summaries to the top 10 |
| Always show DE and FR together, whatever the UI language | Make FR a translation button |
| Export the five SharePoint fields Suva already uses | Invent a new export format |
| Design empty, loading and error states with real wording ([Canatselis](https://world.hey.com/kostac/spot-the-slop-a-ui-designer-s-guide-to-fixing-ai-defaults-4c448c9c)) | Leave spinners and blank panels |
| One primary action per screen | Two equal-weight buttons |

### Copy

| Do | Don't |
|---|---|
| Labels of 1 to 3 words, verb first ("Liste kopieren") | Invented feature names ("Insight Engine") |
| Helpers of one sentence, 12 words or fewer | Paragraphs of onboarding text |
| Sentence case, "und", "bis" / "au", Swiss "ss" ([GOV.UK](https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/style-guides/a-to-z-style-guide/)) | Title Case, "&", "Apr–Jun", "ß" |
| Factual voice: "Gestützt auf E. 4.2" | "I think", "Here is your summary", "Great question" |
| Exact legal terms, unexplained | Explaining Kausalzusammenhang to a Suva lawyer |
| Explain Briefcase's own score in one line | Leave "92" unexplained |
| Real numbers from the crawl ("2'011 Urteile") | Round or made-up stats |
| Summaries in plain paragraphs, "Suva" in both languages | Headings, bullets, "CNA" in French summaries |
| Post-filter summaries for banned words and em dashes | delve, robust, leverage, seamless, nahtlos, innovativ, "nicht nur … sondern auch" |
| "Lawyers" and "rulings" in the pitch | "Empower your legal journey" |

### Look, logo and mascot

| Do | Don't |
|---|---|
| Ink, paper and one accent with a fixed meaning | Purple-to-blue gradients, `indigo-500`, glow, glassmorphism |
| A distinctive heading face and a serif or sturdy reading face for rulings | Inter for headings; handwriting fonts for body text |
| Hand on the frame: borders, rules, highlighters, mascot ([bantender](https://github.com/M4tteoo/bantender)) | Sketch filters on legal text or numbers; rough.js roughness above about 1.5 on data |
| Static filters, displacement scale about 2 to 4 | "Boiling" animated lines on idle UI |
| One idle animation (bob ±3 px, 3.2 s) and one logo settle | The same fade-in on everything |
| Marker colour per evidence criterion, so the style carries meaning | Decorative highlights with no meaning |
| Wordmark from a real font converted to paths, swash under "brief" | Generated lettering of any kind |
| 3 to 5 scripted logo options with one-line rationales ([Vampère](https://github.com/M4tteoo/vampere)) | One generated logo accepted as is |
| Favicon: silhouette, 2 colours, strokes of 2 px or more at 16 px, tested on dark tabs | Downscaling the full wordmark to 16 px |
| Mascot from a real pen and potrace, or a flat-shaded model of 2,000 to 3,000 triangles | Glossy clay, rim light, smooth high-poly render, baked golden light |
| Same framing for all poses; pose chosen by app state | Poses from separate image generations |
| Mascot in intro, loading, empty and done states only | Mascot on the ruling or summary reading surface |
| "Briefcase × Suva" as two separate logos | Suva's logo, colours or anything that reads as an official Suva product |
| List any model used for assets in the technical report | Undisclosed AI-generated assets |

## Conclusion

The research turns the brief's "convince the legal expert" into a design principle: Briefcase should never ask her to trust it. Each score arrives with quotes, a precedent and a counter-argument, and each summary sentence either lights up its source or turns amber. The verification count on Screen 3 is also the team's own QA tool for the 3 to 5 summaries that decide the quality score. Because the ranking picks those summaries, the top of the list must hold the cases the team has checked hardest. The "nothing missed" panel is the one feature no legal-research product offers, and it turns the Recall/F2 metric into something a lawyer can see and stamp.

On the visual side, the winners' lesson is method, not look. The jury will recognise ink bartenders and toy kits. What it rewards is one idea pushed through every asset. For Briefcase that idea is the marker: the same rough swash that underlines "brief" in the logo highlights the evidence in every ruling, so the brand and the product's core claim are one gesture. Several questions stay open: Suva's brand colours, which of the two house styles dominates the hidden summaries, whether five-judge panels can be detected reliably from headers, and whether Suva's lawyers prefer the bilingual three-column review, which no existing product has validated.
