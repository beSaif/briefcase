# Briefcase on a Hugging Face Docker Space (deploy/huggingface/deploy.sh stages and uploads it).
# Self-contained: code, results/ snapshot and the decisions (the two release zips) are in the Space repo.
# The SQLite DB is built at image build time, so the Space starts instantly.  HF runs the container as
# uid 1000 and expects the app on port 7860.  No LLM key: the UI serves the committed snapshot; set
# LLM_NAME / LLM_BASE_URL / LLM_API_KEY as Space secrets only if new triage or summaries should run.
FROM ghcr.io/astral-sh/uv:0.12.17 AS uv

FROM python:3.13-slim-bookworm
COPY --from=uv /uv /usr/local/bin/uv
RUN useradd -m -u 1000 user && mkdir -p /home/user/app && chown user /home/user/app
USER user
WORKDIR /home/user/app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/home/user/app/.venv \
    PATH=/home/user/app/.venv/bin:$PATH \
    SUVA_ROOT=/home/user/app PYTHONUNBUFFERED=1
# playwright (+ greenlet, pyee) is only used by the one-off crawler, never at runtime
ARG UV_SKIP="--no-install-package playwright --no-install-package greenlet --no-install-package pyee"
COPY --chown=user pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --extra relevance $UV_SKIP
COPY --chown=user src ./src
COPY --chown=user judgements ./judgements
COPY --chown=user results ./results
COPY --chown=user LICENSE ./
RUN uv sync --locked --no-dev --extra relevance $UV_SKIP
# relevance pack: bge-m3 (passage matching to Suva's picks) baked into the image; the Hub is offline at runtime
ENV HF_HOME=/home/user/app/hf-cache
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-m3')"
ENV HF_HUB_OFFLINE=1
# the data and pages zips of one GitHub release (deploy.sh puts exactly one pair in the Space)
COPY --chown=user suva-*.zip /tmp/
RUN for z in /tmp/suva-*.zip; do python -m zipfile -e "$z" . || exit 1; done \
 && suva db init
# relevance scoring runs here, in the cloud (CPU, bge-m3 baked in above): with the Space's LLM_API_KEY build secret
# Apertus writes the missing cards and judge answers; without it, stored ones are reused and the rest scores on rules
RUN --mount=type=secret,id=LLM_API_KEY,mode=0444,required=false \
    if [ -s /run/secrets/LLM_API_KEY ]; then LLM_API_KEY="$(cat /run/secrets/LLM_API_KEY)" suva relevance --no-export; \
    else suva relevance --no-llm --no-export; fi
EXPOSE 7860
CMD ["suva", "serve", "--host", "0.0.0.0", "--port", "7860"]
