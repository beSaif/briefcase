# Architecture

One Python package (`src/suva`, CLI `suva`), one SQLite file, one model endpoint. Everything that
runs for the lawyers is in a single container image (`Dockerfile`). The only thing it calls at
runtime is an OpenAI-compatible **Apertus v1.5** endpoint.

```mermaid
flowchart LR
  subgraph BUILD["Build time (one-off, internet)"]
    direction TB
    BG["bger.ch daily 'Neue Entscheide' lists<br/>(saved in a browser, committed)"]
    ES["entscheidsuche.ch<br/>open-data full texts"]
    CR["bger-har / bger-crawl / bger-enrich<br/>(src/bger)"]
    REL[("GitHub Release zip<br/>data/&lt;pool&gt;/decisions/*.json")]
    PKG["PyPI wheels (uv.lock), python:3.13-slim,<br/>Apertus weights from Hugging Face (self-hosted only)"]
    BG --> CR
    ES --> CR
    CR --> REL
  end

  subgraph RT["Runtime: one container (suva-bger image), no outbound traffic except the LLM"]
    direction TB
    IN[("data/  decisions<br/>judgements/  55 Suva summaries + Excel list<br/>results/  committed snapshot (JSONL)")]
    DB[("var/suva.db  SQLite + FTS5<br/>decisions · triage · summaries ·<br/>overrides · feedback · examples · labels")]
    TR["suva triage<br/>features → logistic model → score 0–100<br/>+ DE/FR explanation"]
    SU["suva summarize<br/>Eckdaten → case note → DE ‖ FR writers<br/>→ fix-ups → verification → repair"]
    LLM["suva.llm<br/>OpenAI-compatible client<br/>cache var/llm_cache.db"]
    API["suva serve<br/>FastAPI JSON API + static UI<br/>(no CDN, no web fonts)"]
    JOB["background jobs<br/>(score / summarise on demand)"]
    EXP["exports: CSV/XLSX list,<br/>HTML summaries (SharePoint layout)"]
    IN -- "suva db init (~15 s)" --> DB
    DB --> TR --> DB
    DB --> SU --> DB
    TR -. "candidates only:<br/>legal question for the explanation" .-> LLM
    SU --> LLM
    API <--> DB
    API --> JOB --> TR & SU
    API --> EXP
    DB -- "suva db export" --> IN
  end

  AP["Apertus v1.5 70B<br/>CSCS/Keera gateway  or  vLLM on own GPUs<br/>(LLM_NAME · LLM_BASE_URL · LLM_API_KEY)"]
  U(["Suva lawyers<br/>(browser)"])
  REL --> IN
  LLM -- "HTTPS /chat/completions" --> AP
  U <--> API
```

## Data flow

1. **Ingest** (`suva db init`, `store.init`): the crawled decisions (`data/`), Suva's example summaries
   and its Q4 2025 / Q1 2026 relevance list (`judgements/`) go into `var/suva.db`. Into an empty DB
   it also imports the committed `results/` snapshot (triage rows, summaries, overrides, feedback),
   then builds the full-text index. The step is idempotent.
2. **Triage** (`suva triage`, `src/suva/triage`): deterministic evidence per decision, a small logistic
   model fitted on Suva's labelled quarters, calibrated so that 50 is the validated "relevant" cut.
   Apertus reads only the ~6 % candidate decisions, and only to state the legal question in the
   explanation; it does not change the score.
3. **Summaries** (`suva summarize`, `src/suva/summarize`): for the top-N decisions, a checked case note
   followed by German and French versions written in parallel in Suva's house style (few-shot
   examples, terminology), each verified against the judgement.
4. **Review** (`suva serve`, `src/suva/api` + `src/suva/web`): sortable list with score and explanation,
   the judgement, both summaries (edit / approve), relevance overrides, search over judgements and
   summaries, adding a judgement by pasting it, exports. Every edit is logged in `feedback`, and
   overrides feed back into the next triage fit.
5. **Snapshot** (`suva db export`): the four result tables go to `results/*.jsonl`, which are committed.
   That way a fresh clone shows every score and summary without an API key.

`suva run` chains 1 → 2 → 3 → 5 and is resumable. Triage rewrites only rows whose model signature
changed, summaries already stored are skipped, and every LLM response is cached.

## Build time vs runtime dependencies

| | Build time (once, needs internet) | Runtime |
| --- | --- | --- |
| Data | bger.ch lists (saved via browser), entscheidsuche.ch full texts → GitHub Release zip | local files only (`data/`, `judgements/`, `results/`) |
| Code | PyPI wheels pinned in `uv.lock`; base image `python:3.13-slim-bookworm`, `uv` | the built image / virtualenv; no package downloads |
| Model | Apertus v1.5 weights from Hugging Face (only when self-hosting) | **one** OpenAI-compatible Apertus v1.5 endpoint (`LLM_BASE_URL`) |
| UI | – | HTML/CSS/JS served by the app itself; no CDN, fonts or trackers |
| Other services | – | none (no external DB, queue, search, telemetry) |

Without the model endpoint the system keeps working read-only: the UI serves the stored scores and
summaries, edits, overrides, search and exports work, and only new LLM work (summarising another
decision, the Apertus reading in an explanation) is unavailable. A rule-based explanation is the
fallback.

## Target architecture

**Primary: (a) on-premise. Also (b) air-gapped.** The image runs on any container host on Suva's own
infrastructure. Apertus v1.5 is open-weight (`swiss-ai/Apertus-v1.5-70B` / `-8B`) and is served by
vLLM on Suva's own GPUs, with `LLM_BASE_URL` pointing at it. The application then has **no external
network dependency at runtime**:

* the data, the model weights and the container images are brought in at build time (`docker save` /
  `docker load`, the weights directory, the data zip), so the same setup works **air-gapped**;
* the single runtime dependency is the Apertus v1.5 endpoint, which in this setup is inside Suva's
  network;
* all state is one SQLite file plus a JSONL snapshot, so backup is a file copy.

**(c) Sovereign Swiss cloud** works with the same image: either on a Swiss-operated, Swiss-jurisdiction
provider (any container platform plus a GPU host or Swiss-hosted Apertus endpoint), or with the
CSCS/Keera gateway that the hackathon used, where inference runs at CSCS in Switzerland. For Azure,
`deploy/azure/` (Container Apps, Key Vault, Azure Files, optional vLLM GPU VM, all in Switzerland
North) gives Swiss data residency. Whether a US provider's Swiss region meets Suva's sovereignty
requirement is a legal decision, not a technical one.

What changes between the three: only `LLM_BASE_URL` / `LLM_API_KEY` and where the container runs.
No code changes.
