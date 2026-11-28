# Technical report — Briefcase, Ctrl+Free

- **Challenge partner:** Suva
- **Challenge:** Identification of relevant Federal Court judgements and preparation of a legal summary
- **Event:** On-site Zurich
- **Team:** Ctrl+Free — Saifudeen Kolikara (lead), Jumainah Khan, Wolfram Willuhn, Abhinav Kumar, Ahmed Fentaw
- **Demo:** [youtu.be/A920wLVzZnU](https://youtu.be/A920wLVzZnU)
- **Live app:** [besaif-briefcase.hf.space](https://besaif-briefcase.hf.space/#/start)

## 1. Summary

Each quarter Suva's legal service goes through about 2,000 new Federal Supreme Court decisions,
picks about 30 that matter for accident insurance and summarises each in German and French. We built
a review tool for that work. It scores every decision from 0 to 100 and explains the score in German
and French. It writes both summaries in Suva's house style with Apertus v1.5 70B and checks every
cited consideration, article and outcome against the judgement. The lawyer then edits, approves,
overrules and exports in Suva's formats. Apertus makes the relevance call: rules pick
the 6 % of decisions worth reading, and Apertus reads each with its structural facts and the estimate
of a small statistical model fitted on Suva's two complete quarterly lists; its probability that Suva
writes the ruling up is the score. Out of sample, our top 30 contains 20 of Suva's 28 decisions for 2025 Q4 and
17 of 31 for 2026 Q1. That is a recall@30 of 0.63, against 0.59 for ranking by subject area and 0.49
for the keyword "Suva"; recall@100 is 0.97, and F2 on the submitted list is 0.70. We also summarised 43 judgements whose human summary the
pipeline never saw. None of the 299 consideration numbers cited in those summaries is missing from
its judgement, and all 86 texts state the outcome correctly (one confirmed by hand). Content is
weaker: a development audit of the final top-10 summaries found an error or omission in each of
the 20 texts, mostly real facts in the wrong context or a missed lead point, which no automatic check
catches. The summaries are drafts that a lawyer must check against the judgement. The deliverable ranks the 2,096 decisions decided in Q2 2026
(`results/predictions_q2_2026.csv`) and includes DE and FR summaries of 35 of the 41 listed, among them all 10 decided in June. The system is
one container, and its only runtime dependency is an OpenAI-compatible Apertus endpoint, which can
be self-hosted for on-premise or air-gapped use.

## 2. Architecture

One Python package (`src/suva`, command `suva`), one SQLite file with a full-text index, one model
endpoint. Figure 1 shows the parts; [`docs/architecture.md`](docs/architecture.md) has the Mermaid
source and the data flow step by step. `suva run` chains database build, triage, summaries of the
top N and the snapshot to `results/`. It can be resumed.

![Figure 1: build-time data acquisition, the runtime container and the Apertus endpoint](docs/report/architecture.svg)

*Figure 1. Components and data flow. Build time needs the internet once (data, packages, weights).
At runtime the container talks only to the Apertus endpoint (dashed: candidate decisions only).*

### 2.1 Relevance triage (`src/suva/triage/`)

1. **Evidence (all 7,780 decisions, deterministic).** Subject area (accident, invalidity, other
   social, private insurance), merits or inadmissible, single judge, five-judge panel, leading case
   (BGE), Suva or another accident insurer as a party, UVG/ATSG citations, length.
2. **Candidates (rules, 489 decisions, 6.3 %).** Rulings on the merits in accident, military,
   invalidity or private insurance, or with a concrete accident-insurance link; all 59 labelled
   decisions are among them. Apertus reads only these; the rest are never relevant.
3. **Statistical estimate (the hint).** L2 logistic regression (C = 0.1) over 12 structural
   features, fitted on Suva's 2025 Q4 and 2026 Q1 lists; largest weights: merits ruling in social
   insurance, accident insurance, invalidity insurance.
4. **Apertus decides (`decide.py`).** Apertus 70B reads Suva's criteria, the judgement, the
   structural facts, Suva's pick rate for that kind of ruling and the estimate, marked as a hint to
   overrule when the content says otherwise, and returns its probability (0–100) that Suva writes
   the ruling up, with a reason. **That probability is the score**; ties go by the estimate, which
   non-candidates keep (capped at 9.99). List: score ≥ 10, the F2-optimal cut transferred between
   the labelled quarters. Bands: high ≥ 50, medium ≥ 10.
5. **Explanation.** DE and FR: the legal question (Apertus, `assess.py`), the structural reasons,
   Apertus's reason and its verdict with the estimate it read; chips for what moved the estimate.
6. **Showing the calculation.** "How we got this score" says who set it and recomputes the estimate
   factor by factor. Held-out track record: 16 of 26 picked at 80–100, 18/27 at 50–80, 11/33 at
   10–50, 14/3,849 under 10.

**Which "Q2".** 59 of the 60 entries on Suva's list match a Federal Supreme Court decision. All 59
fall in their quarter by *decision* date, but only 39 by *publication* date. So the submitted list
ranks the 2,096 decisions *decided* from 1 April to 30 June 2026. As a hedge,
`predictions_q2_2026_published.csv` ranks the 2,011 published in Q2 with the same model.

*Table 1. Held-out ranking: each labelled quarter is scored by a model fitted on the other quarter
only (`results/triage_eval.json`). 2025 Q4: 1,930 decisions, 28 relevant; 2026 Q1: 2,005, 31 relevant.*

| Ranking | R@30 Q4 | R@30 Q1 | R@30 pooled | R@50 | R@100 | F2 list |
| --- | --- | --- | --- | --- | --- | --- |
| Keyword "Suva" (most mentions first) | 0.50 | 0.48 | 0.49 | 0.51 | 0.53 | 0.45 |
| Subject area accident insurance | 0.71 | 0.48 | 0.59 | 0.73 | 0.73 | 0.65 |
| Statistical estimate alone (12 structural features) | 0.68 | 0.61 | 0.64 | 0.83 | 0.97 | 0.67 |
| Apertus decides, without the estimate in the prompt | 0.71 | 0.52 | 0.61 | 0.85 | 0.97 | 0.65 |
| **Shipped: Apertus decides, estimate as hint** | **0.71** (20) | **0.55** (17) | **0.63** | **0.81** | **0.97** | **0.70** |

R@50, R@100 pooled; "F2 list" uses the other quarter's cut; one case = 0.017 recall (95 % interval on
R@30 about ±0.12). At score ≥ 10: 29 selected in Q4 (precision 0.69, recall 0.71), 57 in Q1 (0.44,
0.81). 2025 Q3: 14 of Suva's 23 examples in the top 30. Q2 2026: 29 high + 12 medium = 41 listed,
against about 34 relevant expected by the estimate (F2 favours a somewhat longer list).

**What Apertus adds.** Inside the accident-insurance merits block Suva picked 20 of 26 rulings in
Q4 and 23 of 44 in Q1. Apertus follows the estimate (rank correlation 0.8), overrules it where it
reads the case differently, and gives the best F2. Its own yes/no is too strict for the list (F2
0.59). Without the structural evidence it did no better than judgement length (Table 2).

*Table 2. Ordering inside the accident-insurance merits block: ROC AUC with 2025 Q4 / 2026 Q1 as the
held-out quarter (0.5 = chance).*

| Signal | AUC | Result |
| --- | --- | --- |
| Apertus 70B rubric (Suva's write-up criteria, Q3 key statements, full text) | 0.65 / 0.53 | no gain over length |
| Same rubric, `apertus-v1-5-70b-thinking` (~720 reasoning tokens per call) | 0.48 / 0.54 | worse |
| Apertus listwise rating in batches of 10, other quarter's choices as context | 0.35 / 0.57 | unstable between shuffles |
| TF-IDF similarity to Suva's human summaries | 0.73 / 0.52 | inconsistent |
| Judgement length alone | 0.65 / 0.73 | kept as a feature |

### 2.2 Summaries (`src/suva/summarize/`)

1. **Parse.** The judgement is split into header, facts, numbered considerations and operative part.
   Parties, insurer, appellant and the outcome are extracted without the model.
2. **Case note (1 call).** Apertus writes a structured note in the judgement's language: legal
   question, facts, principles and their application (each tied to a consideration number), and the
   outcome. Each point carries a verbatim quote; code finds the quote in the judgement, and the
   consideration containing it becomes the reference (a quote found nowhere is dropped). Points
   that only restate the cantonal court or a party are recognised and marked.
3. **Writers (2 calls, in parallel).** German and French are written from the same checked note and
   the full judgement; neither is a translation of the other. Each prompt has four few-shot examples
   from Suva's 55 summaries. They are chosen for similar cases, with a preference for summaries
   written natively in the target language and for lawyer-approved ones. Each prompt also gets the
   matching entries of a DE↔FR terminology table (130 pairs mined from the parallel examples), then
   accuracy rules, which come before the house-style rules.
4. **Fix-ups and verification.** Deterministic edits: statute abbreviations normalised from German,
   French or Italian sources, dates, the closing line ("Le recours de l'assurée est rejeté.").
   Then checks: cited considerations and articles exist in the judgement; outcome and remand
   addressee match the operative part; no outcome in the facts; words in the other language; length;
   passages copied from a few-shot example; the same date twice in a sentence; DE and FR citing
   different considerations; amounts, percentages and dates absent from the judgement.
5. **Repair (only if problems).** One short call returns span edits, which are kept only if the
   number of problems goes down. The summary is stored with its verification report for the lawyer.

One uncached summary took 78 s and 92 s in two final measurements (3–4 calls, 23–32k prompt and
about 2,300 completion tokens); the time depends on gateway load (28.8 s before the hardening).

**Evaluation.** We ran leave-one-out on Suva's 55 summaries: 12 dev cases for tuning, and 43 test
cases run once with the pipeline as it then stood. Each judgement's own human summary is excluded from the
few-shots, and terms found only in that summary are withheld. No human summary shares more than six
consecutive words with the material in the prompts.

*Table 3. 43 held-out judgements; zero-shot = Apertus 70B with a plain instruction
(`results/summary_eval.json`).*

| Measure | Ours DE | Ours FR | Zero-shot DE | Zero-shot FR |
| --- | --- | --- | --- | --- |
| Considerations cited / not in the judgement | 155 / 0 | 144 / 0 | 0 / 0 | 0 / 0 |
| Articles cited / not in the judgement | 37 / 1 | 32 / 1 | 22 / 0 | 36 / 1 |
| Outcome stated / correct (automatic check) | 43 / 43 | 43 / 42 ¹ | 22 / 19 | 30 / 29 |
| Recall of the considerations the human cites | 0.40 | 0.42 | 0.00 | 0.00 |
| Recall of the articles the human cites | 0.64 | 0.66 | 0.50 | 0.57 |
| Suva terminology recall | 0.68 | 0.67 | 0.52 | 0.59 |
| chrF vs. human summary | 44.5 | 45.0 | 39.0 | 43.4 |
| Mean words (human: 206 DE, 236 FR) | 218 | 271 | 160 | 329 |
| Texts with words in the other language | 0 | 0 | 4 | 1 |

¹ The flagged case (8C_318/2025) is correct on manual reading; the checker also flags 1 of 14 human FR summaries.

Table 3 was produced *before* the final hardening (quotes in the case note, accuracy rules, the new
checks) and was not re-run on the test set. The hardened pipeline was regression-checked on the 12
dev cases only (same scorer; figures from development, as `var/` is git-ignored): median length
ratio to the human summary DE/FR 1.39/1.60 → 1.15/1.33; outcome correct 12/12 → 12/12; references
or articles not in the judgement 0 → 0; chrF 44.3/46.5 → 45.0/45.1; ROUGE-L 0.19/0.22 unchanged;
terminology recall 0.64/0.70 → 0.63/0.68.

We cite about three times as many considerations as the humans (299 vs 96; precision against
their references 0.12 DE, 0.14 FR); some authors write an abstract "Leitsatz" with almost no
references. Overlap scores reward resembling one author; the grounding rows do not depend on style.
`results/summary_eval_samples.md` sets six test cases next to the human versions.

### 2.3 Review UI and learning loop (`src/suva/api/`, `src/suva/web/`)

FastAPI with plain HTML/CSS/JS, with no build step and no CDN; the interface is in German or French.
The **inbox** sorts and filters by score, date, case number, band, chamber, language and summary
status. The **decision view** puts the judgement next to the DE and FR summaries. Consideration
references link into the judgement, verification notes are listed, and the lawyer can edit, approve
and record a relevance verdict. Other features:
- summarise any decision on demand as a background job, including one the triage scored low;
- full-text search over judgements, generated summaries and Suva's own summaries;
- exports: CSV/XLSX in the columns of Suva's quarterly list, and HTML in the layout of Suva's
  SharePoint `Export_*.html`;
- a validation view against the labelled quarters.

Approved or edited summaries become preferred few-shot examples. Relevance verdicts enter the next
triage fit as labels (weight 3) and fix that decision's own score.

![Figure 2: decision view](docs/report/ui-decision.png)

*Figure 2. Decision view for 8C_137/2025 (score from before Apertus decided): explanation, evidence chips and
verdict buttons; below, the judgement next to the German and French drafts (references are links).
More screenshots, including the inbox: `docs/screenshots/`.*

### Target architecture (mandatory)

**Primary: (a) on-premise; also (b) air-gapped.** The image runs on any container host. Apertus v1.5
is open-weight and can be served by vLLM on Suva's own GPUs, with `LLM_BASE_URL` pointing at it. The
data zip, the image (`docker save`/`docker load`) and the weights are brought in at build time, so
nothing leaves the network at runtime. State is one SQLite file plus a JSONL snapshot; a backup is a
file copy. **(c) Sovereign Swiss cloud:** the same image runs on a Swiss container platform with a
Swiss-hosted endpoint, such as the CSCS/Keera gateway we used (inference at CSCS in Switzerland).
For Azure, [`deploy/azure/`](deploy/azure/README.md) provides Bicep and a script for Switzerland
North: Container Apps with one replica, Key Vault for the key, Azure Files for the lawyers' edits,
and an optional vLLM GPU VM. Whether a US provider's Swiss region counts as sovereign is Suva's
legal call. Switching between the three changes `LLM_BASE_URL`, `LLM_API_KEY` and the host, not the
code.

| | Build time (once, internet) | Runtime |
| --- | --- | --- |
| Data | bger.ch lists (saved in a browser), entscheidsuche.ch texts → release zip | local files only |
| Code | PyPI wheels pinned in `uv.lock`, `python:3.13-slim-bookworm` | the image (377 MB, non-root, no secrets) |
| Model | Apertus v1.5 weights from Hugging Face (self-hosting only) | one OpenAI-compatible Apertus v1.5 endpoint |
| Other | – | none: no CDN, web fonts, telemetry, external DB or queue |

Without the endpoint the system runs read-only. Stored scores and summaries, edits, verdicts,
search and exports work; explanations of new decisions fall back to rule-based text.

## 3. Use of Apertus

- **Model:** `apertus-v1-5-70b` (swiss-ai/Apertus-v1.5-70B) for every model call in the product.
  `-thinking` was measured for triage (Table 2) and not adopted; the 8B model was not tested.
- **How it is used:** inference only, no fine-tuning. It does structured extraction (triage
  reading, case note, both JSON), generation (DE and FR writers) and repair (span edits). For
  evaluation it served as the zero-shot baseline and as a judge.
- **Where it runs:** CSCS/Keera gateway (`https://gateway.keera.ch/api/v1`), set only through
  `LLM_NAME`, `LLM_BASE_URL` and `LLM_API_KEY`. Any OpenAI-compatible server works unchanged. To
  self-host the 70B model: about 140 GB of bf16 weights (four 80 GB GPUs) and vLLM with
  `--max-model-len 65536`, because the case-note call sends up to 140,000 characters (about 40k
  tokens).

| Call | When | Input | Output (max tokens) |
| --- | --- | --- | --- |
| Triage reading | each of 489 candidates | German prompt: Suva lawyer role, relevance criteria, key statements from Q3 2025 examples (nothing from the evaluation quarters); judgement | JSON: legal question DE/FR, rationale, relevance (700) |
| **Triage decision (sets the score)** | each of 489 candidates | same criteria; structural facts in words, Suva's pick rate for that kind of ruling, the statistical estimate as a hint; judgement | JSON: decision, probability 0–100, reason DE/FR (400) |
| Case note | per summary | instructions, judgement | JSON note: points with consideration number and verbatim quote (2,000) |
| Writer DE, FR | per summary, parallel | style rules, 4 few-shots, terms, checked note, judgement | summary (1,600) |
| Repair | only on verification problems | summary, list of problems | JSON span edits (900) |

All calls use temperature 0; a degenerate writer output is retried once at 0.3. Every request is
cached in `var/llm_cache.db` under its full content, so local re-runs reproduce the same outputs for
free. Prompts: `src/suva/triage/assess.py`, `src/suva/triage/decide.py`, `src/suva/summarize/prompts.py`.

**Apertus as judge was not informative.** We ran a blind comparison in both orders. Apertus preferred
our summaries over Suva's own (DE: 4 wins, 0 losses, 39 ties or order-dependent; FR: 19, 0, 23). It
also preferred zero-shot output over Suva's (FR: 13, 0, 30). We do not use it as evidence of quality.

**Other models.** Two models were used only during development, which the briefing allows:
Claude Code (Anthropic Claude Opus 5.5) helped write the software, and ElevenLabs `eleven_v3`
read the demo video's narration. Neither runs in the product. No model other than Apertus v1.5
produces any score, explanation, summary or evaluation judgement in this repository.

## 4. Data

- **bger.ch "Neue Entscheide" daily lists** (publication date, subject area, BGE flag): saved through
  a browser and committed (`data/*/raw/news/`, `data/*/index.jsonl`).
- **entscheidsuche.ch**, an open-data mirror of the court's decisions: the full texts, parsed into
  header, facts, considerations and operative part. They are published as the release zip
  `data-2026-11-27` (about 360 MB unpacked, too large for git).
- **Suva** (challenge repository, `judgements/`): 55 human DE+FR summaries (`Export_*.html`) and the
  complete list of relevant decisions for 2025 Q4 and 2026 Q1 (`BG_Urteile_2025_Q4_2026_Q1.xlsx`, 60
  rows).

| Folder | Selection | Decisions | Labels | Use |
| --- | --- | --- | --- | --- |
| `data/train/` | **decided** 1 Jul 2025 – 31 Mar 2026 | 5,684 | Q3 2025 (1,749): 23 examples, list incomplete · Q4 2025 (1,930): 28 · Q1 2026 (2,005): 31 | fitting, held-out tests |
| `data/q2-2026-decided/` | **decided** 1 Apr – 30 Jun 2026 | 2,096 | hidden (Suva) | **submitted ranking** |
| `data/q2-2026/` | **published** 1 Apr – 30 Jun 2026 | 2,011 (533 decided in Q1) | hidden | alternative ranking |

Together the pools hold 7,780 distinct decisions: 4,807 German, 2,582 French and 391 Italian.
Suva's Q1 2026 list has 32 rows, but one is a cantonal court decision (Basel-Landschaft), which
leaves 31. The 55 examples were decided between July 2025 and March 2026 and are split 12 dev /
43 test.

**Licence and personal data.** Swiss copyright law does not protect decisions of authorities
(Art. 5 para. 1 lit. c URG). The court publishes its decisions with the parties anonymised (A.,
B. …). Judges, clerks, lawyers and companies are still named, as published, and we left them in.
Suva's summaries carry their authors' names, as in Suva's export. Suva said at the workshop that the
example data raises no data-protection issue. We collected no data from people. The lawyers' edits
and verdicts (`results/overrides.jsonl`, `feedback.jsonl`) are empty in this snapshot. In production
they would be Suva's internal records. `.env`, `var/` and model weights are git-ignored.

## 5. Limitations

**Triage.**
- More than one in three of Suva's choices is not in our top 30 (held-out recall@30 0.63; 0.55 for
  Q1 2026). The top 50 holds 0.81 of them and the top 100 0.97. Letting Apertus decide costs about
  one case at recall@30 against the estimate alone, which is within noise, and gains F2 on the list.
- Of the 22 held-out misses, 16 are invalidity-insurance rulings on the merits (ranks 34–117), which
  Apertus rates 5–12 %. The other 6 are accident-insurance rulings at ranks 36–42 (all in Q1 2026),
  which Apertus put at 10 %: on the list, but below the top 30.
- Apertus's probabilities are coarse (16 Q2 rulings share 75), so the statistical estimate orders
  rulings inside a value. Q2 2026 has 38 accident-insurance rulings on the merits for about 30
  places; 37 of them are on the list.
- The estimate rests on 59 positives from two quarters. If Suva's priorities changed in Q2, the
  structural features will not see it; Apertus reads the content but still sees the estimate.

**Summaries.**
- **Audit of the top 10.** An AI-assisted development audit (not a lawyer's review, not product
  output) read the ten top-ranked Q2 judgements (ranking before Apertus decided; five are still in the top 10) against their DE and FR summaries after the final
  hardening and regeneration (`docs/audit/top10_audit.md`; labelled error set `review_notes.json`).
  It lists at least one error or omission in each of the 20 texts (17 have an entry in the labelled
  set): real figures or dates in the wrong context ("ab September 2016 eine halbe und ab September
  2016 eine ganze Rente", 8C_654), a cantonal finding presented as the Federal Court's (8C_470), a
  missing lead point (8C_184, 8C_459), a dropped condition (8C_184 FR). The hardening fixed a reversed
  legal rule in the rank-1 case, Italian abbreviations and a wrong gender in the rank-2 (Italian)
  case, and invented facts and an invented remand; four top-10 FR texts are still too long (334–444 words).
- The verification report catches reference, article, outcome, remand and terminology problems, not
  misstatements of content. Every summary has to be checked against the judgement.
- **Grounding check measured and left off** (`docs/audit/grounding_eval.json`). Apertus names a
  supporting passage per sentence and code checks that it occurs in the judgement. On 49 of the 60
  top-30 texts (11 replies were invalid JSON) it flagged 6 of the 18 labelled errors, but 150 of
  448 sentences, of which 6 were real; median 43 s per call. It ships off (`SUVA_SUM_GROUNDING=1`).
  The deterministic figures check (0 false flags on 891 human sentences) is on, but flags no
  generated sentence, because the wrong figures are real ones in the wrong place. As with triage, an
  Apertus judgement step did not beat simple checks.
- Before the hardening, the 43 test cases showed the same kinds of error: facts copied from a
  few-shot example (8C_508/2025), a reversed rule (8C_626/2024), a wrong statute in 2 of about 180
  article citations.
- No Suva lawyer has reviewed any output.

**Operations.**
- The Azure deployment has not been run against a live subscription. Self-hosting Apertus with vLLM,
  and with it the air-gapped setup, is documented but untested; all our runs used the CSCS/Keera
  gateway.
- One SQLite file means one replica; more replicas need a server database. The UI has no login of
  its own: put it behind Entra ID or an internal ingress.
- New quarters need the bger.ch daily lists saved by hand, because bot protection (Imperva) blocks
  scripts.
- Without the cache, a new gateway run may not give byte-identical text. A single uncached summary
  took between 29 s and 139 s depending on gateway load; with 8 concurrent requests the median was 53 s.

## 6. Reproducibility

**Hardware and runtime.** Everything except the model ran on a laptop (Intel i5-1334U, 12 threads,
14 GB RAM, no GPU), on Linux with Python 3.14 via `uv` (Python ≥ 3.11 is required; the image uses
3.13). Apertus ran on the CSCS/Keera gateway. No random seeds are involved: the statistical estimate
is deterministic, and model calls use temperature 0 and are cached. The exact commit is the one that
contains this PDF (`git log -1 -- TeamName_Report.pdf`); the PDF is built from this file with
`uv run python docs/report/build_pdf.py`.

### Getting the data

Requirements: `git`, [`uv`](https://docs.astral.sh/uv/) and the GitHub CLI `gh`
(logged in with `gh auth login`).

```bash
git clone https://github.com/beSaif/briefcase.git && cd briefcase
uv sync
gh release download data-2026-11-27 --pattern '*.zip'
unzip -o suva-data-2026-11-27.zip       # fills data/ (-o: index files already in the repo are replaced by identical copies)
unzip -oq suva-pages-2026-11-27.zip     # bger.ch pages for the decision view's original-ruling panel
wc -l data/*/index.jsonl                # 2011 q2-2026 · 2096 q2-2026-decided · 5684 train
```

The folders are described in §4. Each has `index.jsonl` (one line per decision: case number,
decision and publication date, subject area, title, BGE star) and `decisions/<id>.json` (language,
header, facts, considerations, operative part, full text).

### Running it and getting our numbers back

The UI and all results work **without an API key**, because every score, explanation and summary is
in the committed `results/`. For new model work, set `LLM_NAME=apertus-v1-5-70b`, `LLM_BASE_URL` and
`LLM_API_KEY` (environment or git-ignored `.env`, see `.env.example`).

```bash
uv run suva db init          # var/suva.db from data/ + judgements/ + results/ (~15 s, idempotent)
uv run suva serve            # review UI on http://127.0.0.1:8000/
uv run pytest                # offline tests, a few seconds
docker compose up --build -d # same UI on http://localhost:8080/
uv run suva run --top 30     # with a key: DB, triage, DE+FR summaries of the top 30, snapshot (resumable)
```

| Result | Command | Key | Time |
| --- | --- | --- | --- |
| Table 1 estimate rows and baselines | `uv run suva triage --eval --no-llm` | no | ~30 s |
| Table 1 shipped row, Q3 check | `uv run suva triage --eval` | yes (or `var/llm_cache.db`) | ~20 min, 489 decisions |
| Q2 ranking with explanations | `uv run suva triage --pool q2-2026-decided --pool q2-2026` | yes | gateway-bound |
| Table 3 | `uv run suva summarize --eval --set test --baseline` (see `--help`) | yes | ~1.1 M prompt tokens |

`--no-llm` never calls the endpoint: it reuses Apertus decisions from `var/llm_cache.db` and scores
any other candidate by the estimate (marked "estimate only" in the model column); it leaves the
committed CSV alone. With the cache, a re-run reproduces the shipped figures exactly (the 238
held-out decisions of our validation run came back from the cache unchanged). Per-case summary scores are in `summary_eval.json` (`final_per_case`). The Table 2 AUCs come
from exploratory scripts that are not in the CLI; `triage_eval.json` records only the results.

### Rebuilding the data from source

The bger.ch daily "Neue Entscheide" lists (`data/*/raw/news/`) are committed, because bger.ch's bot
protection (Imperva) blocks automated access; they were saved through a normal browser and extracted
with `uv run bger-har`. Full texts come from the open-data mirror
[entscheidsuche.ch](https://entscheidsuche.ch), so a rebuild never contacts bger.ch (about one hour):

```bash
uv run bger-crawl --since 2026-04-01 --until 2026-06-30 --out data/q2-2026
for i in 1 2 3; do uv run bger-crawl --by-decision-date --since 2025-07-01 --until 2026-03-31 --out data/train --shard $i/3 & done; wait
uv run bger-crawl --by-decision-date --since 2026-04-01 --until 2026-06-30 --out data/q2-2026-decided
for d in data/train data/q2-2026-decided; do uv run bger-enrich $d --lists data/train/raw/news data/q2-2026/raw/news; done
```

## License

Code: Apache-2.0 (`LICENSE`). This report: Creative Commons Attribution 4.0 (CC-BY-4.0). All
HackApertus projects are open-sourced.

## References

1. Suva. *Identification of relevant Federal Court judgements and preparation of a legal summary.*
   Challenge description (`challenge_description.md`) and workshop transcript
   (`suva_workshop_transcribed.txt`), HackApertus Zurich 2026.
2. Swiss AI Initiative. Apertus v1.5 model cards: <https://huggingface.co/swiss-ai/Apertus-v1.5-70B>,
   <https://huggingface.co/swiss-ai/Apertus-v1.5-8B>.
3. Swiss Federal Supreme Court. Decisions and daily lists of new decisions: <https://www.bger.ch>.
4. entscheidsuche.ch. Open-data collection of Swiss court decisions: <https://entscheidsuche.ch>.
5. Federal Act on Copyright and Related Rights (URG, SR 231.1), Art. 5.
6. M. Popović. chrF: character n-gram F-score for automatic MT evaluation. *WMT 2015*.
7. F. Pedregosa et al. Scikit-learn: Machine learning in Python. *JMLR* 12, 2011.
8. W. Kwon et al. Efficient memory management for large language model serving with PagedAttention
   (vLLM). *SOSP 2023*.
9. Repository documents: `docs/architecture.md`, `deploy/azure/README.md`, `results/triage_eval.json`,
   `results/summary_eval.json`, `results/summary_eval_samples.md`.
