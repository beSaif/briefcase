<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/briefcase-on-dark.png" />
    <img src="docs/brand/briefcase.png" width="230" alt="Briefcase logo: a brown leather briefcase with a luggage tag that reads briefcase" />
  </picture>
</p>

<h1 align="center">Briefcase</h1>

<p align="center">The Federal Supreme Court's rulings of the quarter, ranked for Suva and briefed in German and French.</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/hackapertus-on-dark.png" />
    <img src="docs/brand/hackapertus.png" height="40" alt="Hack Apertus" />
  </picture>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="docs/brand/suva.png" height="30" alt="Suva" />
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="docs/brand/swissai.png" height="30" alt="Swiss AI Initiative (Apertus)" />
  &nbsp;&nbsp;&nbsp;&nbsp;
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/cscs-on-dark.svg" />
    <img src="docs/brand/cscs.svg" height="34" alt="CSCS, Swiss National Supercomputing Centre" />
  </picture>
</p>

<p align="center">Team <b>Ctrl+Free</b> on the Suva case at «Hack Apertus» Zurich, 27–28 Nov 2026. Built on Apertus v1.5.</p>

Suva's legal service reads about 2,000 new Federal Supreme Court rulings a quarter, picks the 30 or
so that matter for accident insurance and summarises each one in German and French. Briefcase does
the first pass. Rules set aside most rulings; for the rest, Apertus records how the court reasoned and
compares the ruling with the rulings Suva already picked, and a small model turns that into a score. Then it writes
both briefs in Suva's house style. The lawyer checks each brief against the original ruling, fixes
it, approves it or overrules the pick, and Briefcase learns from those calls.

Tested on Suva's own list for Q1 2026, ranked by a model that had not seen it: 19 of Suva's 31 rulings made our
top 30, and within accident-insurance rulings the ranking reaches AUC 0.73 (rules alone: 0.50). The current numbers
for both labelled quarters are in `results/relevance_eval.json`.

<p align="center">
  <img src="docs/screenshots/briefcase-ruling.png" width="900" alt="A ruling in Briefcase: the assessment, the German brief, and the original ruling with the cited consideration marked" />
</p>
<p align="center">
  <img src="docs/screenshots/briefcase-list.png" width="900" alt="The list: 29 rulings matter to Suva, picked from 2,096" />
</p>
<p align="center">
  <img src="docs/screenshots/briefcase-missed.png" width="900" alt="Nothing missed? Suva's rulings found in our top 30, 50 and 100" />
</p>

<p align="center">
  <a href="https://besaif-briefcase.hf.space/#/start">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/brand/hf-spaces-on-dark.svg" />
      <img src="docs/brand/hf-spaces.svg" height="40" alt="Open Briefcase on Hugging Face Spaces" />
    </picture>
  </a>
</p>

**Try it live:** [besaif-briefcase.hf.space](https://besaif-briefcase.hf.space/#/start) &nbsp;·&nbsp; **Demo video:** [youtu.be/A920wLVzZnU](https://youtu.be/A920wLVzZnU)

---

## 🎯 The Challenge

### Identification of relevant Federal Court judgements and preparation of a legal summary

**Team:** Ctrl+Free

Template repository for [Hack Apertus](https://hackapertus.ch/) submissions.
Every project keeps the same layout, so organizers and judges find the same
things in the same place.

Submissions must use the v1.5 Apertus model family.
The submission must comply with the [HackApertus T&C](https://hackapertus.ch/terms-and-conditions) and the [model and challenge requirements](https://hackapertus.notion.site/zurich-challenges-model-requirements)


## 🔧 Resources & Tools

Check our resources & tools page for more information:
[Resources & Tools](https://hackapertus.notion.site/zurich-resources-tools)

| Models           | URL                                      |
|------------------|------------------------------------------|
| Apertus v1.5 8B  | [huggingface.co/swiss-ai/Apertus-v1.5-8B](https://huggingface.co/swiss-ai/Apertus-v1.5-8B)  |
| Apertus v1.5 70B | [huggingface.co/swiss-ai/Apertus-v1.5-70B](https://huggingface.co/swiss-ai/Apertus-v1.5-70B) |

## The structure

Keep the files and directories as shown below — don't rename or move them.

| Path | What it is |
| --- | --- |
| `README.md` | The challenge description and submission requirements |
| `technical_report.md` | The deeper write-up: architecture, evaluation, limitations |
| `challenge_description.md` | Complete Challenge description incl. deliverables 
| `LICENSE` | Apache-2.0 |
| `src/` | Your code |

## Environment

- Include instructions for running the project in your technical report.
- Use the following environment variables:
```
LLM_NAME — name and version of the model
LLM_BASE_URL — endpoint base URL
LLM_API_KEY — your API key
```

## 🚀 Quick start

The UI runs **without an API key**: every score, explanation and summary is committed in `results/`.
The key is only needed to triage or summarise anew.

**Prerequisites:** `git`, [`uv`](https://docs.astral.sh/uv/), the GitHub CLI `gh` (logged in), about
1.5 GB of disk. Docker is optional.

```bash
git clone https://github.com/beSaif/briefcase.git && cd briefcase
uv sync                                                    # Python >= 3.11, locked dependencies
gh release download data-2026-11-27 --pattern '*.zip'      # judgements (see technical_report.md §6)
unzip -o suva-data-2026-11-27.zip                          # fills data/
unzip -oq suva-pages-2026-11-27.zip                        # the rulings as bger.ch shows them
```

**Model endpoint** (any OpenAI-compatible Apertus v1.5 server). Set the three variables in the
environment, or copy `.env.example` to `.env` (git-ignored):

```bash
LLM_NAME=apertus-v1-5-70b
LLM_BASE_URL=https://gateway.keera.ch/api/v1
LLM_API_KEY=...
```

**Run:**

```bash
uv run suva db init        # SQLite DB in var/ from data/ + results/ (~15 s, idempotent)
uv run suva serve          # review UI on http://127.0.0.1:8000/  (--port 8080 if 8000 is taken)
uv run suva db import      # only after pulling a newer results/ into an existing var/suva.db
```

**End-to-end pipeline:** build the DB, score every ruling (relevance), write DE + FR summaries of the top 10,
snapshot to `results/`. It is resumable, so re-running continues where it stopped:

```bash
uv run suva run                                  # --pool q2-2026 --top 30 for other choices
uv run suva run --offline                        # no LLM: DB + committed snapshot only (default without a key)
uv run suva relevance --help; uv run suva summarize --help   # the stages on their own
```

**Relevance scoring** (`suva relevance`, the score behind every list, band, export and summary queue).
The gate keeps social-insurance chambers 8C/9C, accident or disability insurance, decided on the merits (all of Suva's
picks); every other ruling scores 0 with the reason. For the gated rulings:
- **Legal-point card:** Apertus records how the court reasoned (refines a rule, or only applies settled law; full or arbitrariness review).
- **Grounded judge:** Apertus compares the ruling with the closest rulings Suva picked, and their Suva summaries, found by bge-m3 passage matching.
- **Score:** logistic regression over 11 answers (gate, card, judge), fitted on Suva's lists; each labelled quarter is
  scored by a model fitted on the other one, and a labelled ruling is only compared with picks decided before its quarter.
- **Assessment:** the reason in German and French, chips weighted by how much each factor moved the score, the legal
  question and rule from the card, the closest Suva pick with its matching consideration marked in the original, and
  "How we got this score" factor by factor. Expert verdicts pin a ruling's score and join the next fit.
How it was found: [`analysis/relevance_learning/`](analysis/relevance_learning/README.md).

```bash
uv sync --extra relevance                        # torch + sentence-transformers (bge-m3); not needed to serve results/
uv run suva relevance                            # all pools -> triage + relevance rows, results/ snapshot + Q2 CSVs
uv run suva relevance --no-llm                   # re-score from the stored cards / judge answers, no Apertus calls
uv run suva relevance --id <decision id>         # one ruling (e.g. added by hand)
```

**Docker** (port 8080 on the host; `data/` is mounted read-only, the DB is built at the first start):

```bash
docker compose up --build -d                     # http://localhost:8080/  (reads .env if present)
SUVA_UID=$(id -u) docker compose run --rm app suva run   # full pipeline; results/ written as your user
# or without compose (add --env-file .env for the LLM):
docker build -t suva-bger . && docker run --rm -p 8080:8000 -v "$PWD/data:/app/data:ro" suva-bger
```

**Tests** (offline, a few seconds): `uv run pytest`

Architecture and target deployment (on-premise / air-gapped / Swiss cloud): [`docs/architecture.md`](docs/architecture.md).
Azure: [`deploy/azure/README.md`](deploy/azure/README.md).

## 📦 Submission Requirements & Deliverables

The submission must:
1. follow the template repo and include all prerequisite files and definitions
2. run end-to-end when judges try to run it

### Git repo (URL)
- Create your repo from this template (**Use this template**).
- Keep the layout as it is: don't rename or move its files.
- Set the repo to PUBLIC (Settings --> Collaborators --> Manage Visibility)
- Submit the URL of YOUR Git repo (keep it to 'public').

### Technical Report (pdf)
- Update [technical_report.md](technical_report.md) in this repository with all the details for your submission.
- Upload a pdf of your technical report to the root of the repo, named as `TeamName_Report.pdf`.
- Format: pdf, max. 6 pages w/o references
- Submit the pdf of the technical report.

### Demo video (URL)
- Max. 2 min demo video of your prototype
- Add the link to the **Demo** field at the top of [technical_report.md](technical_report.md)
- Submit the URL of the video.

### Pitch deck (pdf)
- Max. 10 slides

## Getting started

1. Click **Use this template** to create your own repository.

## License

All Hack Apertus projects are open-sourced. Please check our Terms & Conditions for specific licensing details (6. What you build is open source): https://hackapertus.ch/terms-and-conditions

## Support

### FAQ
💡 https://hackapertus.ch/faq

### Contact

💬 In case you have questions, join the conversation on Discord. Alternatively, send an email to “hello@hackapertus.ch”.
