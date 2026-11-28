# Deploying to a Hugging Face Space

Live: [huggingface.co/spaces/beSaif/briefcase](https://huggingface.co/spaces/beSaif/briefcase)
(app at [besaif-briefcase.hf.space](https://besaif-briefcase.hf.space)). The Space is public, so its
files (code, `results/`, the data zips) can be browsed by anyone.

The Space is a Docker Space on **CPU Upgrade** hardware (8 vCPU, 32 GB, $0.03/hour from HF credits),
which sleeps after one hour without visitors and wakes on the next visit. Free CPU Basic hardware
and "protected" visibility (app public, files private) both need HF PRO.

It serves the committed `results/` snapshot, and Apertus is set up through three Space secrets
(`LLM_NAME`, `LLM_BASE_URL`, `LLM_API_KEY`; see below), so new scoring and summaries run there too.
Edits, approvals and new results made in the Space last until it restarts or goes to sleep; nothing
is written back.

| File | What it is |
| --- | --- |
| `Dockerfile` | The Space image: uid 1000, port 7860, unzips the decisions and builds the DB at build time |
| `space-card.md` | The Space's `README.md` (title, emoji, `sdk: docker`, `app_port: 7860`) |
| `deploy.sh` | Stages the bundle from `HEAD` plus the data release and uploads it |

## Redeploy

Every push to `main` that touches `src/`, `judgements/`, `results/`, `pyproject.toml`, `uv.lock`,
`LICENSE` or this folder redeploys the Space through
[`.github/workflows/deploy-hf.yml`](../../.github/workflows/deploy-hf.yml), which runs `deploy.sh`
with the repo secret `HF_TOKEN` (a Hugging Face write token). It can also be started by hand from
the Actions tab. To deploy from your own machine instead:

```bash
deploy/huggingface/deploy.sh                       # from the repo root; needs `hf auth login` and `gh`
RELEASE=data-YYYY-MM-DD deploy/huggingface/deploy.sh   # with another data release
DRY_RUN=1 deploy/huggingface/deploy.sh             # stage only, upload nothing
hf spaces logs beSaif/briefcase --build            # follow the build (~1 min)
```

## Create the Space again (only if it was deleted)

`hf repos create` cannot pick the hardware, and creating on free CPU Basic needs PRO, so create it
with the Python client, then run `deploy.sh`:

```bash
uv run --no-project --with huggingface_hub python -c "
from huggingface_hub import create_repo
create_repo('beSaif/briefcase', repo_type='space', space_sdk='docker', private=True,
            space_hardware='cpu-upgrade', space_sleep_time=3600)"
# make it public later: update_repo_settings('beSaif/briefcase', repo_type='space', private=False)
```

## Relevance scoring and summaries in the Space

The image build runs `suva relevance` after `suva db init`, so the scores are computed in the cloud, on the Space's
CPU, with bge-m3 baked into the image. With an `LLM_API_KEY` Space secret (available to the build as a build secret)
Apertus also writes the missing legal-point cards and judge answers; without it the stored ones are reused and the
remaining rulings score on the rules alone. A rebuild (`Factory rebuild` or the next push) re-runs it.

## The model key (Space secrets)

`LLM_NAME`, `LLM_BASE_URL` and `LLM_API_KEY` are Space secrets, not part of the bundle, so a redeploy
keeps them. Set or rotate them from the local `.env` without the key passing through the shell
history; the Space restarts on its own:

```bash
grep -E '^LLM_(NAME|BASE_URL|API_KEY)=' .env | hf spaces secrets add beSaif/briefcase --secrets-file -
hf spaces secrets ls beSaif/briefcase
curl -s https://besaif-briefcase.hf.space/api/meta     # "llm": {"configured": true, ...}
```

The Space is public, so any visitor can start triage or summary jobs on this key. To switch the
model off again (the app falls back to the snapshot and shows "No language model set up"):

```bash
hf spaces secrets delete beSaif/briefcase LLM_API_KEY
```
