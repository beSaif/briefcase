# Technical report — `project name`, `team name`

A deeper write-up than the README: what you built, how it works, and what the
numbers say.

- **Challenge partner:** Suva
- **Challenge:** Identification of relevant Federal Court judgements and preparation of a legal summary
- **Event:** On-site Zurich
- **Team:** `team name` — `member`, `member`, `member`
- **Demo:** `link to video`

## 1. Summary

The problem, your approach, and the headline result in one paragraph.

## 2. Architecture

Components, data flow, and where each one runs. Put diagrams in `docs/` and
reference them here.

### Target architecture (mandatory)

State which of the three architectures your project is deployable in, and how
it meets that constraint:

- **a) On-premise** — on the organisation's own infrastructure, under its own administration.
- **b) Air-gapped** — with no external network connection at runtime.
- **c) Sovereign Swiss cloud** — on a cloud platform operated in Switzerland, under Swiss jurisdiction, with Swiss data residency.

List any external dependencies, and separate build time from runtime.

## 3. Use of Apertus

- **Model:** `e.g. swiss-ai/Apertus-v1.5-8B`
- **How it is used:** inference | fine-tuning | evaluation | red-teaming | agents / tool use
- **Where it runs:** `local weights, hosted endpoint, ...`

Prompts, adapters, quantisation, serving stack — whatever a reader needs to
rebuild your setup.

## 4. Data

What you used, where it came from, and its licence. Flag anything personal or
non-redistributable, and keep it out of the repository (see `.gitignore`).
If data comes from human subjects or contains personal information, describe
how consent was obtained.

## 5. Limitations

Where it breaks, what you did not test, and known failure modes.

## 6. Reproducibility

What a judge needs to get your numbers back: hardware, runtime, seeds, and the
exact commit.

### Getting the data

Requirements: `git`, [`uv`](https://docs.astral.sh/uv/) and the GitHub CLI `gh`
(logged in with `gh auth login`).

```bash
git clone https://github.com/beSaif/suva.git && cd suva
uv sync
gh release download data-2026-11-27 --pattern '*.zip'
unzip -o suva-data-2026-11-27.zip       # fills data/ (-o: index files already in the repo are replaced by identical copies)
wc -l data/*/index.jsonl                # 2011 q2-2026 · 2096 q2-2026-decided · 5684 train
```

| Folder | Contents |
| --- | --- |
| `data/train/` | 5,684 decisions **decided** 1 Jul 2025 – 31 Mar 2026 (training; contains all of Suva's example cases) |
| `data/q2-2026-decided/` | 2,096 decisions **decided** 1 Apr – 30 Jun 2026 (**test pool**) |
| `data/q2-2026/` | 2,011 decisions **published** on bger.ch 1 Apr – 30 Jun 2026 (not used for predictions; its saved list pages supply publication metadata) |

Each folder has `index.jsonl` (one line per decision: case number, decision and
publication date, subject area, title, BGE star) and `decisions/<id>.json`
(language, header, facts, considerations, operative part, full text).

**"Q2 2026" means decision date.** The pitch slide says decisions "published"
1 Apr – 30 Jun 2026, but Suva's own list (`judgements/BG_Urteile_2025_Q4_2026_Q1.xlsx`)
files every case by decision date: all 58 of its Federal Court cases fall in the
quarter of their decision date, only 38 in the quarter of their publication date
(e.g. 8C_802/2023, decided 27 Mar, published 23 Apr 2026, is listed under Q1).
Training (`data/train/`), evaluation (`src/evaluate.py`) and the Q2 predictions
therefore all select decisions by decision date, and the June summaries cover
decisions dated June 2026.

**Known gap:** 600 of the 2,096 Q2 decisions (92 in chambers 8C/9C, 521 decided in
June) were published between 1 Jul and 27 Aug 2026, a period with no saved bger.ch
list pages. They have no publication date, list subject area, title or BGE star in
`index.jsonl`. The subject area is also in the decision header (`subject` in
`decisions/<id>.json`), so triage reads it from there. Only the BGE star is lost; in
the training data it marks just 4 of Suva's 58 relevant cases.

### Rebuilding the data from source

The bger.ch daily "Neue Entscheide" lists (`data/*/raw/news/`) are committed, because
bger.ch's bot protection (Imperva) blocks automated access; they were saved through a
normal browser and extracted with `uv run bger-har`. Full texts come from the
open-data mirror [entscheidsuche.ch](https://entscheidsuche.ch), so a rebuild never
contacts bger.ch (about one hour):

```bash
uv run bger-crawl --since 2026-04-01 --until 2026-06-30 --out data/q2-2026   # by publication date; feeds bger-enrich
for i in 1 2 3; do uv run bger-crawl --by-decision-date --since 2025-07-01 --until 2026-03-31 --out data/train --shard $i/3 & done; wait
uv run bger-crawl --by-decision-date --since 2026-04-01 --until 2026-06-30 --out data/q2-2026-decided
for d in data/train data/q2-2026-decided; do uv run bger-enrich $d --lists data/train/raw/news data/q2-2026/raw/news; done
```


## License

Creative Commons Attribution 4.0 (CC-BY-4.0). All HackApertus projects are open-sourced.

## References
