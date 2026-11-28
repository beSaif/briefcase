# syntax=docker/dockerfile:1
# Suva BGer triage + summaries: review UI / API and the batch pipeline in one image.
#
#   docker build -t suva-bger .                      # app only; mount data/ at /app/data
#   docker build --target bundle -t suva-bger:bundle .   # + data/ baked in (Azure, air-gapped transfer)
#
# No secrets in the image: LLM_NAME / LLM_BASE_URL / LLM_API_KEY come from the runtime environment
# (--env-file .env, compose env_file, Key Vault reference on Azure).  Without them the UI serves the
# committed results/ snapshot.  The SQLite DB is built into /app/var at the first start (~15 s).

ARG PYTHON_IMAGE=python:3.13-slim-bookworm

FROM ghcr.io/astral-sh/uv:0.12.17 AS uv

# ---------------------------------------------------------------- build: locked virtualenv
FROM ${PYTHON_IMAGE} AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /app
COPY pyproject.toml uv.lock ./
# playwright (+ greenlet, pyee) is only used by the one-off crawler (bger.crawl), never at runtime
ARG UV_SKIP="--no-install-package playwright --no-install-package greenlet --no-install-package pyee"
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project --extra relevance $UV_SKIP
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --extra relevance $UV_SKIP \
 && find /app/.venv -depth -type d -name tests -path "*/site-packages/*" -exec rm -rf {} + \
 && find /app/.venv -name "*.pyx" -o -name "*.pxd" -o -name "*.c" | xargs -r rm -f

# ---------------------------------------------------------------- runtime
FROM ${PYTHON_IMAGE} AS app
LABEL org.opencontainers.image.title="suva-bger" \
      org.opencontainers.image.description="Triage and DE/FR summaries of Swiss Federal Supreme Court decisions for Suva (Apertus v1.5)" \
      org.opencontainers.image.licenses="Apache-2.0"
# uid 10001, gid 0: also runs under an arbitrary uid with group 0 (OpenShift-style, compose `user:`)
RUN useradd --uid 10001 --gid 0 --no-create-home --home-dir /app suva
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
# relevance pack: bge-m3 (passage matching to Suva's picks) baked into the image; the Hub is offline at runtime
ENV HF_HOME=/app/hf-cache
RUN /app/.venv/bin/python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-m3')" \
 && chown -R 10001:0 /app/hf-cache && chmod -R g=u /app/hf-cache
COPY src ./src
COPY judgements ./judgements
COPY results ./results
COPY LICENSE ./
RUN python -m compileall -q src \
 && mkdir -p /app/var /app/data \
 && chown -R 10001:0 /app/var /app/results \
 && chmod -R g=u /app/var /app/results
ENV PATH=/app/.venv/bin:$PATH \
    SUVA_ROOT=/app \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HF_HUB_OFFLINE=1
USER 10001:0
VOLUME ["/app/var"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=180s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/meta', timeout=8)"]
CMD ["suva", "serve", "--host", "0.0.0.0", "--port", "8000"]

# ---------------------------------------------------------------- app + data (self-contained image)
FROM app AS bundle
COPY --chown=10001:0 data ./data

# ---------------------------------------------------------------- default target (last stage): app without data
FROM app
