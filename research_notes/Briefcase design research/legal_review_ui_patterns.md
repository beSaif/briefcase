# UI patterns that make lawyers trust AI triage and AI-written case summaries

Scope: screen patterns from legal-tech products and HCI research for Briefcase, a prototype for Suva (Swiss accident insurer). Suva lawyers screen every new Swiss Federal Supreme Court (BGer) ruling each month, pick the relevant ones, write DE and FR summaries and post them to SharePoint. They tried Copilot and found it "not nearly good enough". Research done 2026-11-27. Vendor pages are marketing claims unless noted.

## Q1. How do the main legal AI products show citations, sources and confidence?

### Takeaway
The products converge on one pattern. Every AI statement carries an inline citation. Clicking it opens the cited passage in the source, either in a side panel or a document preview with the passage highlighted. A citation that could not be validated is shown differently (for Lexis, no link). Confidence is rarely a global number. Where it appears (vLex Vincent), it is per source and means "how well this source answers the question". Swiss incumbents (Swisslex ONE, Weblaw Lawsearch AI, Silex) use the same "source for every statement, one click to the passage" contract and stress Swiss hosting.

### Cited Findings
**Legora (Tabular Review)**
- Tabular Review is "an AI-powered spreadsheet that extracts key insights from thousands of documents, each one cited to its source". Each document is a row and each prompt is a column, and users can set formats, filter and sort. — [Legora, Tabular Review](https://legora.com/product/tabular-review)
- "Each cell can be expanded to show reasoning and source documents, ensuring trust and transparency." — [Legora, Tabular Review](https://legora.com/product/tabular-review)
- Review controls: "Mark as Reviewed, Lock Cells and Review Mode" give "guardrails needed for structured, reliable teamwork". Teams turn their knowledge into reusable templates. — [Legora, Tabular Review](https://legora.com/product/tabular-review)
- January 2026: users can comment on any cell, row or column (right-click > Comment). An activity sidebar logs comments added and resolved and "changes made to values". An Overview sidebar gives "a reliable trail" of how a review evolved. — [Legora blog, Collaborating in Tabular Review, 19 Jan 2026](https://legora.com/blog/collaborating-in-tabular-review)

**Harvey**
- Harvey Vault is used for bulk document review and querying thousands of documents. "Citations are surfaced alongside answers so an attorney can verify the underlying source directly." (third-party review) — [legalai.guru, Harvey AI Review 2026](https://legalai.guru/harvey-ai-review/)
- Harvey says teams "extract 20M+ terms in review tables" (vendor-reported). — [Harvey, Introducing Agent Builder, 9 Mar 2026, as cited by AI Vortex](https://www.aivortex.io/legal/ai-tools/harvey-ai-use-cases/)
- Harvey's Word integration redlines against firm or client playbooks. Contract agents "take the first pass… applying the right playbook, generating redlines, and escalating what needs a lawyer's judgment." — [Harvey blog, AI contract review 2026](https://www.harvey.ai/blog/how-ai-is-transforming-contract-review-software)

**Same pattern elsewhere (good build references)**
- NetDocuments Tabular Review (Aug 2026): "in-cell citations linking back to the source text… Hovering over a cell displays the passage supporting the extracted answer, and clicking opens a preview of the document with the relevant passages highlighted." — [LawSites, Aug 2026](https://www.lawnext.com/2026/08/netdocuments-adds-tabular-review-and-automatic-extraction-of-legal-authorities-to-its-platform.html)
- GC AI "Exact Quote": "click the citation in chat, the source passage highlights in Doc View." — [GC AI, Legal AI Tools 2026](https://gc.ai/blog/legal-ai-tools)

**LexisNexis (Lexis+ AI / Protégé)**
- Lexis marketed "100% hallucination-free linked legal citations connected to source documents". — [LLRX, Apr 2026](https://www.llrx.com/2026/04/hallucinations-by-west-lexis-ai/)
- After the Stanford study, LexisNexis said its *linked* citations are hallucination-free and that "a citation without a link means it could not be validated". — [AI Vortex summary of Jeff Pfeifer statement, Artificial Lawyer 24 May 2024](https://www.aivortex.io/legal/guides/ai-hallucination-rate-legal-tools/)
- "Shepard's Verify extends verification across AI-assisted and lawyer-created documents, helping legal professionals assess citation status, quotations…" — [CCBJ, Lexis+ Protégé](https://ccbjournal.com/news/lexis-prot%C3%A9g%C3%A9-redefines-integrated-ai-for-lawyers)

**Thomson Reuters (CoCounsel / Westlaw Deep Research)**
- Westlaw Deep Research "recognizes KeyCite validity signals like red or yellow flags and factors them into its analysis", flagging cases that may be overruled or treated negatively. — [Thomson Reuters, What is Deep Research](https://legal.thomsonreuters.com/blog/what-is-deep-research-the-ai-research-assistant-that-thinks-like-a-legal-expert/)
- The CoCounsel skill gives "a concise response, grounded in primary legal authorities from Westlaw". — [TR CoCounsel help](https://www.thomsonreuters.com/en-us/help/cocounsel/legal/navigation/skills-and-workflows/skills-prompts-workflows/westlaw-deep-research.html)

**vLex Vincent AI**
- A right-hand panel lists legal authorities, each with "that source's most-relevant passage in a block quote", plus a click-through to the primary source. The memo embeds links to every authority it cites. — [vLex, Fact-Checking Generative AI, Mar 2024](https://vlex.com/news/fact-check-ai-vincent)
- Each source gets a "confidence score" that "reflects how well a particular legal source answers the user's question" (100% in their screenshot). — [vLex](https://vlex.com/news/fact-check-ai-vincent)
- To counter LLM sycophancy, every memo has a section on "Exceptions and Legal Caveats". Users can "modify the list of authorities considered", which vLex calls the "Clear Box". — [vLex](https://vlex.com/news/fact-check-ai-vincent)

**Swiss products (most relevant to a Suva judge)**
- Swisslex ONE: the AI search "cites the source for each statement". "With every answer you see the judgments, acts and commentaries it is based on. One click takes you to the cited passage." — [Swisslex product overview](https://www.swisslex.ch/en/product/overview)
- Swisslex "Search contexts": settings such as "Case law, Zurich, since 2020" can be saved so the next question searches there directly. — [Swisslex](https://www.swisslex.ch/en/product/overview)
- Swisslex Workflows can "regularly search for judgments on your case… and compile a report". They run on a schedule (daily, or every 7/14/28 days) and email results, as PDF if wanted, "only when there are new hits". — [Swisslex](https://www.swisslex.ch/en/product/overview)
- Swisslex runs "an open-source model ourselves" on its own servers in two Swiss data centres, and user data is not used for training. — [Swisslex](https://www.swisslex.ch/en/product/overview)
- Weblaw Lawsearch AI chat gives "fully formulated and verified answers. Individual statements are supported by source references. Citations and references are checked and linked as part of the answer-generation process". In "Deep" mode a "Research History" lays out the process, "including the quality checks applied". — [Weblaw, Lawsearch AI continues to grow, 18 Sep 2026](https://www.weblaw.ch/en/community/newsatweblaw/2026/lawsearch-ai-w%C3%A4chst-weiter.html)
- Weblaw: sources appear on demand or "by default on the right-hand side of the fully formulated answer" (the CEO's preferred setting). A "Newly Added" view shows collection growth, and sources and time periods can be added as one-click filters. — [Weblaw](https://www.weblaw.ch/en/community/newsatweblaw/2026/lawsearch-ai-w%C3%A4chst-weiter.html)
- Silex (Swiss startup) "cites as it reasons and reasons exclusively on the official sources of Swiss law", with "Federal Court rulings cited to the decision". Questions can be scoped by canton, field of law and source type. — [Silex product](https://silex.legal/en/product)

### Inferences
- The table stakes are (a) a citation on every statement, (b) one click to the exact passage, highlighted, and (c) a visible difference between verified and unverified citations. A Suva expert who knows Swisslex or Weblaw will expect all three. Without them Briefcase will look like Copilot.
- Vincent's per-source "how well it answers" score and Everlaw-style 0–100 relevance scores (Q4) are the accepted forms of confidence. A global "the AI is 87% confident" number is not.
- The Swiss incumbents' Swiss hosting and in-house open-source model claims fit the HackApertus rule of open weights only. Briefcase can make the same point, e.g. "runs on Apertus, Swiss open model, no data leaves".

### Gaps
- No primary Harvey help docs or screenshots of its citation hover UI turned up (Harvey-domain search returned nothing). The description relies on third-party reviews.
- Luminance, Spellbook's citation UI, Casetext (now CoCounsel) and Jus Mundi's Jus AI interface were not documented with primary sources this session. The Jus AI search returned only a directory blurb ("combines agentic AI and exclusive content to accelerate research, drafting, analysis and translation"). — [Zevra directory](https://zevra.tech/en/annuaire-legaltechs)
- Lexis "Shepard's Verify" UI details (badge colours, placement) were not confirmed beyond the press-release wording.

## Q2. Which patterns reduce perceived hallucination risk, and what does research say about lawyer trust?

### Takeaway
Purpose-built legal RAG tools still hallucinated 17–33% of the time in Stanford's preregistered study. A common failure is "misgrounding": a real source that does not support the claim. A link to the right document is therefore not enough. The UI has to show the exact supporting sentence so the lawyer can check that it supports the claim. NN/g found that users rarely click citations and over-trust anything that looks well cited, so passages should sit next to the claim with no click needed. Surveys show near-universal AI use but persistent concern about accuracy and unreviewed output.

### Cited Findings
**Stanford RegLab / HAI ("Hallucination-Free?", Magesh, Surani, Dahl, Suzgun, Manning, Ho; tools tested May 2024, published in the Journal of Empirical Legal Studies in 2025)**
- Lexis+ AI, Westlaw AI-Assisted Research and Ask Practical Law AI "each hallucinate between 17% and 33% of the time". — [Stanford RegLab](https://reglab.stanford.edu/publications/hallucination-free-assessing-the-reliability-of-leading-ai-legal-research-tools/)
- Lexis+ AI and Ask Practical Law AI gave incorrect information more than 17% of the time. Westlaw AI-AR hallucinated more than 34% of the time. The pre-registered dataset had more than 200 open-ended queries. — [Stanford HAI](https://hai.stanford.edu/news/ai-trial-legal-models-hallucinate-1-out-6-or-more-benchmarking-queries)
- The tools gave incomplete answers 18%, 25% and 62% of the time. — [Magesh et al. PDF](https://dho.stanford.edu/wp-content/uploads/Legal_RAG_Hallucinations.pdf)
- Typology: an answer is hallucinated if it is incorrect *or* "misgrounded", meaning "the AI tool describes the law correctly, but cites a source which does not in fact support its claims". The query set included false-premise questions, and the tools often failed to correct the user's mistaken premise. — [Stanford HAI](https://hai.stanford.edu/news/ai-trial-legal-models-hallucinate-1-out-6-or-more-benchmarking-queries)
- The same study found GPT-4 hallucinated at about 43%. A separate 2024 Stanford study ("Large Legal Fictions") found 58–88% for general chatbots on legal questions. — [LLRX, Feb 2026](https://www.llrx.com/2026/02/what-the-science-says-about-hallucinations-in-legal-research/)
- In a study of 127 law students, those using a RAG legal tool (Vincent AI) had about the same hallucination rate as students using no AI, while productivity improved. — [LLRX, Feb 2026](https://www.llrx.com/2026/02/what-the-science-says-about-hallucinations-in-legal-research/) (secondary summary; primary study not checked)
- A secondary source reports that longer AI answers correlated with higher hallucination rates in the Stanford data. — [legalai.guru](https://legalai.guru/hallucination-rates/) (not checked against the paper)

**NN/g on citations and explanations (Dec 2025)**
- "People rarely click citation links". Because citations *appear* trustworthy, "this perception alone strengthens confidence in the output". One participant said they trusted the chatbot because they "could just click the source" but never clicked any. — [NN/g, Explainable AI in Chat Interfaces](https://www.nngroup.com/articles/explainable-ai/)
- NN/g recommendations: style citations differently from the answer; "place sources directly next to the specific claim or sentence they support"; "link to the relevant part of the source"; avoid vague labels like "Source" and use meaningful ones; set realistic expectations about verification. — [NN/g](https://www.nngroup.com/articles/explainable-ai/)
- Step-by-step reasoning displays are "often rationalizations generated after the fact" and unfaithful (Turpin et al., NeurIPS 2023). NN/g advises against explanations "that imply certainty or transparency" and prefers sources and stated limitations. — [NN/g](https://www.nngroup.com/articles/explainable-ai/)
- Disclaimers work only if they use plain language, are paired with an action (e.g. "Double-check AI outputs") and sit prominently near the input. NN/g also advises against anthropomorphic language ("I thought about…") in favour of "This answer is based on the following source". — [NN/g](https://www.nngroup.com/articles/explainable-ai/)
- Users notice and appreciate seeing how many sources support a statement and how trustworthy they are (Leiser et al., CHI 2024). — [NN/g, AI Hallucinations](https://www.nngroup.com/articles/ai-hallucinations/)

**Surveys 2024–2026**
- Wolters Kluwer Future Ready Lawyer 2026 (810 legal professionals, US, China, 8 European countries): 92% use at least one AI tool, and 62% save 6–20% of weekly time. — [Wolters Kluwer FRL 2026](https://www.wolterskluwer.com/en/know/future-ready-lawyer-2026)
- Clio Legal Trends 2026: 85% report some AI adoption at their firm (79% in 2025), and 73% of AI-using firms say it improved work quality or value. Consumers worry about "not reviewing AI-assisted work". 82% want to know when their lawyer uses AI, and 70% trust a lawyer more who is open about it. — [2Civility summary of Clio LTR 2026](https://www.2civility.org/lawyers-are-billing-more-time-as-ai-adoption-grows-according-to-2026-clio-legal-trends-report/)
- Thomson Reuters Future of Professionals (4th edition, 2026, more than 1,800 respondents): 34% say AI meets or exceeds expectations where there is a clear AI strategy, against 22% where there is none. — [TR Institute](https://www.thomsonreuters.com/en/institute/c/future-of-professionals)
- TR Future of Professionals 2025 (2,275 respondents): 53% of organisations already see at least one AI benefit. Respondents expect to save about 5 hours a week. — [TR Legal Insight AU](https://insight.thomsonreuters.com.au/legal/resources/resource/future-of-professionals-report-2025-thomson-reuters)
- Bloomberg Law 2026: 83% of lawyers use AI, but only 23% of in-house lawyers use it daily. — [Vaquill, Legal AI Statistics 2026](https://www.vaquill.ai/blog/legal-ai-statistics) (aggregator)

### Inferences
- **Sentence-level evidence beats a document-level link.** Misgrounding is the failure that RAG tools still make. The convincing pattern is therefore claim, then the quoted supporting sentence from the ruling (with Erwägung/considérant number), then click to the highlighted passage. Show the quote inline (hover or always visible). NN/g shows people don't click.
- **A visible "unverified" state.** Following Lexis's logic (linked means validated), a summary sentence whose supporting quote can't be found in the ruling text by an exact or fuzzy string match should be visibly flagged, for example as "no supporting passage found, check". Briefcase can check this deterministically, without trusting the LLM. It is a strong demo moment: "every green sentence was string-matched against the ruling text".
- **"No answer" and "not relevant" states.** Given the incomplete-answer rates and the false-premise failures, an explicit "not relevant to Suva: no UVG/accident-insurance issue found" state with a one-line reason looks more trustworthy than forcing a summary.
- **Avoid fake transparency.** Don't show an LLM "reasoning" stream as the explanation. Show the evidence (quotes, matched criteria) instead, as NN/g advises.
- Use a factual, non-anthropomorphic voice ("Based on E. 4.2:"), not "I think".

### Gaps
- Kim et al. (FAccT 2024, "I'm Not Sure, But…") on uncertainty expressions and reliance is cited by NN/g, but its findings were not read this session. — [NN/g reference list](https://www.nngroup.com/articles/ai-hallucinations/)
- No survey found that is specific to Swiss lawyers' trust in AI.
- No measured data found on how often lawyers actually click citations in legal tools (the NN/g finding is about general chatbots).

## Q3. Human-in-the-loop correction UIs: accept/reject, tracked changes, and "learns from your edits"

### Takeaway
The dominant correction pattern in legal AI is Word-style suggestions: accept or reject each redline, with accepted changes kept as tracked changes under the lawyer's name. A second pattern is review state per item (mark as reviewed, lock, comment, audit log). Products that claim to "learn from your edits" mostly mean playbooks: rules distilled from past redlines or firm standards, applied visibly as pass/fail checks. No product found shows a live "your correction became a few-shot example" indicator. That is open ground for Briefcase.

### Cited Findings
- Spellbook Review: clause-level analysis with automated redline suggestions. "Accept, review, or reject redlines with a click. Accepted suggestions show as tracked changes under the lawyer's name." — [Spellbook, Best Legal AI Agents 2026](https://spellbook.com/learn/best-legal-ai-agent) (vendor)
- Spellbook Playbooks run "rules (clause validation against preferred and fallback positions) and questions (data extraction) to produce a structured checklist of what passed, failed, and needs attention". — [Spellbook](https://spellbook.com/learn/best-legal-ai-agent)
- Swisslex Drafting assistant: "Select a passage and say what you want. Every suggestion comes with its reasons, and you accept or reject it." On Word export, "open suggestions come along as tracked changes, comments as Word comments." — [Swisslex](https://www.swisslex.ch/en/product/overview)
- Legora: Mark as Reviewed, Lock Cells, Review Mode, cell-level comments, and an activity sidebar logging "changes made to values". — [Legora Tabular Review](https://legora.com/product/tabular-review); [Legora blog Jan 2026](https://legora.com/blog/collaborating-in-tabular-review)
- Code & Counsel's 2026 report describes a contract-AI segment tool that "essentially learns from your historical redlines – capturing the repetitive edits lawyers make – and creates an AI model of your playbook to markup new contracts consistently". The vendor named in that passage could not be identified from the excerpt. — [Code & Counsel, State of Legal Contract AI 2026](https://irp.cdn-website.com/73120757/files/uploaded/Code+-+Counsel+_+State+of+Legal+Contract+AI+2026v2-17012fd1.pdf)
- Dioptra markets "playbook distillation [that] learns from your actual negotiation history". — [Dioptra](https://www.dioptra.ai/resources/best-tools-to-redline-from-playbooks-dioptra-vs-competitors-2025) (vendor comparison page)
- Everlaw's predictive coding learns from reviewer coding. A "Conflicts" panel lists documents where the model's prediction disagrees with the human code, and these are used for QC and to improve the model. — [Everlaw, Interpreting Your Predictive Coding Model](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)
- Legora "Share expertise": "Turn your team's knowledge into reusable templates that can be shared and used across your organization." — [Legora](https://legora.com/product/tabular-review)

### Inferences
- **Buildable in a day:** render the AI summary as suggestions. The lawyer edits inline, and the diff against the AI draft is shown as tracked changes (strikethrough and insert). On "Approve", the (ruling excerpt, AI draft, lawyer's final) triple is stored and fed as a few-shot example on the next run. Show that explicitly with a small chip such as "Learned from 3 of your edits (Dr. X, 12 May)", and let the user open and remove those examples. This makes "it learns" visible, which no product found does well.
- For triage corrections: when a lawyer moves a ruling from "Relevant" to "Not relevant" (or back), ask for a one-click reason chip (e.g. "only procedural", "not UVG", "already covered"). Store it as a labelled example and show it in an Everlaw-style "Conflicts" list next month ("the model would have flagged this; you rejected it").
- An audit trail (who approved which summary and when, original AI text kept) addresses the consumer and judicial concern about "not reviewing AI-assisted work" (Clio).

### Gaps
- No primary-source description found of Harvey or Legora explicitly learning from individual user edits. Claims of "memory" or "learning" could not be verified.
- No HCI study found specifically on lawyers' acceptance of edit-learning systems.

## Q4. Triage and inbox patterns for high-volume screening (TAR / e-discovery): scores, borderline queues, recall, elusion

### Takeaway
E-discovery tools solved "prove nothing was missed" years ago. They rank documents on a 0–100 score with a visible cutoff line. They queue the high-scoring unreviewed items ("Prioritize"), surface model-human disagreements ("Conflicts") and poorly understood items ("coverage"). They validate the cut by sampling the discard pile below the cutoff, an elusion test, which yields estimated recall. For Briefcase, a monthly "sample 20 of the rulings we marked not relevant: did we miss any?" step is the direct analogue. It also speaks to the challenge's Recall/F2 scoring.

### Cited Findings
**Relativity Active Learning / Project Validation**
- Project Validation estimates "the accuracy and completeness of your relevant document set if you were to stop the project immediately and not produce any unreviewed documents below the rank cutoff". — [Relativity Server 2025 docs](https://help.relativity.com/Server2025/Content/Relativity/Active_Learning/Elusion_Test.htm)
- Definitions: "Discard pile – the set of uncoded documents with ranks below the rank cutoff". "Rank Cutoff – the numeric cutoff for positive prediction… fixed before Project Validation begins." — [Relativity](https://help.relativity.com/Server2025/Content/Relativity/Active_Learning/Elusion_Test.htm)
- Two modes. "Elusion Only" samples uncoded documents below the cutoff and gives the elusion rate. "Elusion with Recall" samples all documents and calculates "elusion rate, richness, recall, and precision". — [Relativity](https://help.relativity.com/Server2025/Content/Relativity/Active_Learning/Elusion_Test.htm)
- Recall is "the percentage of truly positive documents which were found by the Active Learning process". Documents predicted negative but coded positive during validation count against recall. — [Relativity, Project Validation statistics](https://help.relativity.com/Server2025/Content/Relativity/Active_Learning/Project_Validation_Statistics.htm)
- Skipped documents are handled conservatively: a skipped low-ranking document "increases elusion rate (counts as relevant)". — [Relativity](https://help.relativity.com/Server2025/Content/Relativity/Active_Learning/Project_Validation_Statistics.htm)
- The user specifies a confidence level for elusion when running validation. — [Quizlet Relativity Analytics flashcards](https://quizlet.com/752469279/using-relativity-analytics-high-flash-cards/) (weak source; consistent with Relativity docs)

**Everlaw Predictive Coding**
- The results section is a distribution histogram of prediction scores from 0 to 100. A purple flag marks the max-F1 threshold. A draggable green flag selects documents above or below any score and opens a results table. "Reviewed"/"Unreviewed" toggles stack the two sets. — [Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)
- Moving the green flag moves a line on the precision/recall/F1 chart, so users see the trade-off live (e.g. raising the cutoff to 96 raised precision from 0.60 to 0.70 and dropped recall from 0.64 to 0.40). A table shows predicted vs reviewed relevant/irrelevant counts. — [Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)
- Score semantics are spelled out: a score of 100 vs 85 means a higher *likelihood* of relevance, "not… more relevant". — [Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)
- Distribution shape as a quality signal: bimodal means consistent reviewer decisions, while a peak in the middle means inconsistent coding. — [Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)
- Action items: "Prioritize" (unreviewed documents at or above the cutoff), "Conflicts" (model vs team disagreement, both directions), and "Improve Predictions" (documents with coverage ≤20%, i.e. features the model hasn't seen). A coverage-vs-score scatter lets users lasso regions. — [Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)
- Initial scores need 200 qualified reviewed documents, with at least 50 relevant and 50 irrelevant. Before metrics exist, "Prioritize" uses score ≥90. — [Everlaw, Kicking off your model](https://support.everlaw.com/hc/en-us/articles/16687732760091-Kicking-off-your-Predictive-Coding-Model)
- Models can be frozen during QC or validation so scores stay stable. A banner and history log record who froze the model and when. — [Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)
- Everlaw recommends an elusion test, "reviewing a sample of documents that the model deems to be less likely to be relevant", to estimate how many relevant documents remain. — [Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)
- Everlaw also offers a "Hot, Warm, Cold" rating model. — [Everlaw terms](https://support.everlaw.com/hc/en-us/articles/360000332051-Predictive-Coding-Terms-and-Definitions)
- Brainspace (Reveal): elusion statistics require every document in the validation set to be tagged positive or negative, with no skipping. — [Reveal Brainspace guide](https://docs.revealdata.com/brainspace/docs/supervised-learning-guide)

### Inferences
- **Triage list (build):** a monthly inbox of roughly 300–600 BGer rulings sorted by a 0–100 Suva-relevance score. Three bands: "Relevant" (above cutoff), "Borderline: please decide" (a band around the cutoff) and "Not relevant". Each row shows the docket number, date, chamber, legal area, the score as a bar, and one or two reason chips naming *which criterion matched* ("UVG Art. 6 causation", "Suva party", "IV/UV coordination"), each linked to the quoting sentence. This combines Legora rows with Everlaw scores.
- **"Nothing missed" panel (build, high demo value):** a histogram of all rulings this month with the cutoff line. A slider moves the cutoff and updates "would show N rulings, estimated recall X%" against the labelled Q3 2025–Q1 2026 set. A "Spot-check the discard pile" button draws a random 10–20 below-cutoff rulings for quick yes/no and reports "0 of 20 relevant, elusion ≈ 0% (95% CI…)". This is the Relativity/Everlaw pattern sized for a month's intake.
- **Conflicts list:** rulings where the lawyer's decision disagreed with the model. These feed few-shot examples (Q3) and give a visible feedback loop.
- Recall estimates need labelled data. The historical training window (Q3 2025–Q1 2026) can produce a real recall/F2 number for the demo instead of a made-up one.

### Gaps
- Grossman & Cormack's TAR literature and their stopping and validation protocols were not fetched this session.
- No product found that runs elusion-style validation for case-law alerting (as opposed to e-discovery). This appears new for legal research.

## Q5. What do NN/g and HCI research say about explanations for AI rankings that experts accept?

### Takeaway
Explanations make people more likely to accept the AI's answer *whether or not it is correct* (Bansal et al., CHI 2021). Feature-style explanations such as "these keywords mattered" increased overreliance. Example-based explanations, which show similar past cases and how they were decided, improved decisions and achieved complementary human-AI performance (Chen et al., CSCW 2023). For expert lawyers, the best explanation for "why is this ruling relevant?" is the passage from the ruling plus the most similar past ruling Suva marked relevant, not a confidence number or a reasoning trace.

### Cited Findings
- Bansal et al. (CHI 2021): with AI accuracy comparable to humans, AI assistance gave complementary gains, but "they were not increased by explanations. Rather, explanations increased the chance that humans will accept the AI's recommendation, regardless of its correctness." — [arXiv 2006.14779](https://arxiv.org/abs/2006.14779)
- Chen, Liao, Wortman Vaughan, Bansal (CSCW 2023): prior studies "suggest that [explanations] can increase overreliance when the AI system is wrong". In their study, "feature-based explanations… did not improve participants' decision outcomes and increased their overreliance", while "example-based explanations… improved decision-makers' performance… and helped achieve complementary human-AI performance". People override the AI using intuition about the outcome, the features and the AI's limitations. — [arXiv 2301.07255](https://arxiv.org/abs/2301.07255)
- NN/g: unfaithful reasoning displays risk "promoting trust in a flawed tool". Prefer sources and plain statements of limits. — [NN/g](https://www.nngroup.com/articles/explainable-ai/)
- NN/g: users value seeing how many sources back a statement and how trustworthy they are (Leiser et al., CHI 2024). — [NN/g AI Hallucinations](https://www.nngroup.com/articles/ai-hallucinations/)
- vLex counters sycophancy with an "Exceptions and Legal Caveats" section in each memo, i.e. it shows the counter-argument by default. — [vLex](https://vlex.com/news/fact-check-ai-vincent)
- Everlaw explains what a score means ("likelihood, not degree, of relevance") and exposes "coverage", i.e. when the model is out of its depth. This is a limitation-style explanation. — [Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)
- Microsoft's Aether literature review (2022) on overreliance on AI is a background reference. — [Microsoft Research, Overreliance on AI Literature Review](https://www.microsoft.com/en-us/research/wp-content/uploads/2022/06/Aether-Overreliance-on-AI-Review-Final-6.21.22.pdf) (not read in full)

### Inferences
- For each flagged ruling, show (1) the quoted passages that triggered each Suva criterion, (2) "Similar to: 8C_123/2025, which you marked relevant in Feb" (example-based, using embedding nearest neighbours, which open-weights embeddings allow), and (3) a "Why it might *not* be relevant" line (counter-evidence, vLex-style). Skip SHAP-style keyword weights.
- Show a "low coverage / unusual ruling" flag when nearest-neighbour similarity to any labelled example is low ("the model has seen few rulings like this, check manually"). This is the Everlaw coverage idea and helps experts know when to override.
- Because explanations raise acceptance regardless of correctness, the UI should make *rejecting* as cheap as accepting (one key each) and record both.

### Gaps
- No HCI study found that tests explanation types with lawyers on case-law triage specifically.
- Results from 2024–2026 papers on appropriate reliance (e.g. the 2025 Taylor & Francis paper by Dogru et al.) were not read beyond titles. — [T&F 2025](https://www.tandfonline.com/doi/full/10.1080/12460125.2025.2593251)

## Q6. Catalogue: which screen patterns should Briefcase build, and which convince in a 2-minute demo?

### Takeaway
Seven screens, each based on a proven pattern cited above. The three that make the strongest 2-minute demo: (1) the triage inbox with score bars, reason chips and a cutoff/recall slider; (2) a side-by-side ruling and summary where hovering a summary sentence highlights its source passage in the ruling, with unmatched sentences flagged; (3) "edit the summary, then the next summary picks up your correction" with a visible "learned from your edit" chip. DE/FR review and SharePoint export fill out the workflow but are less impressive in a demo.

### Cited Findings
(Pattern sources, see Q1–Q5 for details.)
- Ranked table with expandable reasoning and source per cell; mark reviewed and lock — [Legora](https://legora.com/product/tabular-review)
- Score histogram, draggable cutoff, live precision/recall, Prioritize/Conflicts/Coverage queues — [Everlaw](https://support.everlaw.com/hc/en-us/articles/360000332211-Interpreting-Your-Predictive-Coding-Model)
- Elusion sample of the discard pile, recall estimate — [Relativity](https://help.relativity.com/Server2025/Content/Relativity/Active_Learning/Elusion_Test.htm)
- Hover to see the supporting passage, click to see it highlighted in the document — [NetDocuments via LawSites](https://www.lawnext.com/2026/08/netdocuments-adds-tabular-review-and-automatic-extraction-of-legal-authorities-to-its-platform.html); [GC AI Exact Quote](https://gc.ai/blog/legal-ai-tools)
- Sources in a right-hand panel by default; research history with quality checks — [Weblaw](https://www.weblaw.ch/en/community/newsatweblaw/2026/lawsearch-ai-w%C3%A4chst-weiter.html)
- One click to the cited passage; saved search contexts; scheduled workflows that email only new hits — [Swisslex](https://www.swisslex.ch/en/product/overview)
- Per-source block-quote, "how well it answers" score, caveats section, editable authority list — [vLex](https://vlex.com/news/fact-check-ai-vincent)
- Accept/reject with reasons; tracked-changes export to Word — [Swisslex](https://www.swisslex.ch/en/product/overview); [Spellbook](https://spellbook.com/learn/best-legal-ai-agent)
- Sources next to the claim, linked to the exact part, with meaningful labels — [NN/g](https://www.nngroup.com/articles/explainable-ai/)
- Example-based explanations outperform feature-based ones — [Chen et al.](https://arxiv.org/abs/2301.07255)
- Apertus is reported to lead open models on Swiss "decision summaries" (71.7) in a Hugging Face benchmark post (snippet only, not read in full) — [HF blog, Swiss legal evals](https://huggingface.co/blog/joelniklaus/swiss-legal-evals)

### Inferences
Catalogue (build effort estimates are mine):

1. **Triage inbox (sortable, relevance-ranked list with reasons).** Columns: score bar (0–100), docket no. and date, chamber/legal area, reason chips (Suva criteria matched), status (New / Reviewed / Approved), language of ruling. Rows grouped by band (Relevant / Borderline / Not relevant), with a count per band. Keyboard: J/K to move, Y/N to accept or reject, with a reason chip on reject. Header: "412 new rulings · 23 relevant · 9 borderline · last run 01.06". *Effort: half a day. Demo value: high.*
2. **Ruling reader with evidence highlighting.** Full ruling text with Erwägungen (E. 1, E. 2…) as anchors. Passages that triggered criteria are highlighted in a colour per criterion, with a legend and a "jump to next highlight" control. A sidebar shows criteria matched or not matched, nearest similar past relevant ruling (example-based), and a "why it may not matter" counterpoint. Link out to the official bger.ch or entscheidsuche.ch URL. *Effort: half a day. Demo value: high.*
3. **Side-by-side source and summary with sentence-level citations.** Left pane is the ruling, right pane the summary. Each summary sentence ends with a chip such as "E. 4.2". Hovering highlights and scrolls to the passage on the left; clicking pins it. Sentences whose supporting quote can't be string-matched in the ruling are shown in amber with "no supporting passage found". The header states "14/15 sentences verified against source". This is the strongest response to Copilot being "not nearly good enough" and to misgrounding. *Effort: one day including the matching. Demo value: highest.*
4. **Bilingual DE/FR summary review.** Three columns (ruling in its original language, which may be DE, FR or IT; DE summary; FR summary), or tabs with synchronised sentence alignment so hovering sentence 3 in DE highlights sentence 3 in FR and the shared source passage. Show the legal terms used as a small glossary diff ("Kausalzusammenhang ↔ lien de causalité"), checked against a Suva term list. Each language has its own Approve button, and each gets a "verified" count. *Effort: half a day if the two summaries are generated sentence-aligned. Demo value: medium-high for a Swiss judge.*
5. **Inline editing and correction that learns.** Edit directly in the summary. The diff against the AI draft is shown as tracked changes, and on Approve the (draft, final) pair is saved. On the next summary, a chip reads "Style learned from 3 approved edits", opening a list of the stored examples with delete. For triage, a rejection with a reason chip becomes a labelled example and shows in a "Conflicts" view. *Effort: half a day (few-shot store and prompt injection). Demo value: high if shown live: edit, regenerate, the change sticks.*
6. **Adjusting relevance criteria.** A "Suva relevance profile" panel lists plain-language criteria (e.g. "UVG causation questions", "Suva is a party", "Integritätsentschädigung", "procedural only: exclude"), each with a weight or toggle and positive and negative example rulings. Changing them re-ranks the inbox live and updates the "would show N, est. recall X%" line (Everlaw slider). Saveable as a named context (Swisslex "search contexts"). *Effort: half a day. Demo value: medium-high (live re-rank is visual).*
7. **"Nothing missed" validation.** A histogram with a cutoff, plus a "spot-check 20 from the discard pile" mini-queue. The resulting badge reads "Elusion 0/20 · est. recall ≥ 9x%", and the month's run is stamped with who validated it. *Effort: a few hours. Demo value: high for a skeptical legal expert; few legal-research products show this.*
8. **Export to SharePoint.** An "Approve and publish" step previews the SharePoint post (DE and FR side by side, docket link, approved-by and date, "AI-assisted, reviewed by" line, in line with the Clio finding that clients trust disclosed AI use). Export as .docx with tracked changes from AI draft to final (Swisslex pattern) and/or as a SharePoint list item or page. Show a monthly digest preview. *Effort: a few hours for the preview and .docx/markdown. A real SharePoint API is optional. Demo value: low-medium, but it closes the loop.*

Suggested 2-minute demo path: open the month's inbox ("412 rulings screened, 23 flagged"), then point at reason chips on the top row. Open the ruling: highlights jump to E. 5.1. Open the side-by-side summary and hover sentences to light up source passages; one amber sentence shows the system flags its own unsupported claim. Edit one phrase in the DE summary and approve; the FR summary and the next ruling show "learned from your edit". Open the "nothing missed" panel (spot-check of the discard pile, recall estimate on the historical data). Finish with publish to the SharePoint preview.

Anti-patterns to avoid, based on the evidence above: a global confidence percentage; chatbot-style "thinking" traces; source lists at the bottom only; vague "Source" labels; first-person AI voice; disclaimers in the footer.

### Gaps
- No primary-source screenshot or teardown found of a bilingual (DE/FR) summary review UI in any legal product. Swisslex, Weblaw and Silex offer language selection, but sentence-aligned bilingual review was not found. Pattern 4 is extrapolated.
- No evidence found on which of these patterns Suva lawyers specifically prefer. The relative demo-value ratings are judgment, not data.
