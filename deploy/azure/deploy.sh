#!/usr/bin/env bash
# Deploy the review UI to Azure Container Apps in Switzerland North.  UNTESTED against a live subscription.
#
#   az login && az account set -s <subscription>
#   export LLM_API_KEY=...        # read from the environment, never echoed or put on a command line
#   deploy/azure/deploy.sh        # from the repository root, with data/ downloaded
#
# Override any of the names below via the environment.  Re-running is safe (idempotent `az` calls;
# the results/ snapshot is uploaded only when the share is still empty).
set -euo pipefail

RG=${RG:-suva-bger}
LOCATION=${LOCATION:-switzerlandnorth}
SUFFIX=${SUFFIX:-$(printf %s "$(az account show --query id -o tsv)$RG" | sha1sum | cut -c1-6)}
ACR=${ACR:-suvabger$SUFFIX}
KV=${KV:-suva-bger-kv-$SUFFIX}
STORAGE=${STORAGE:-suvabger$SUFFIX}
APP=${APP:-suva-bger}
TAG=${TAG:-bundle-$(git rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M)}
LLM_NAME=${LLM_NAME:-apertus-v1-5-70b}
LLM_BASE_URL=${LLM_BASE_URL:-https://gateway.keera.ch/api/v1}
EXTERNAL=${EXTERNAL:-true}

[ -d data/q2-2026-decided/decisions ] || { echo "run from the repo root after downloading data/ (README, Quick start)"; exit 1; }
[ -n "${LLM_API_KEY:-}" ] || echo "note: LLM_API_KEY not set - the UI will serve the results/ snapshot only (set it and re-run to enable jobs)"

echo "== resource group $RG ($LOCATION)"
az group create -n "$RG" -l "$LOCATION" -o none

echo "== container registry $ACR: build + push the self-contained image (code + data + results snapshot)"
az acr create -g "$RG" -n "$ACR" -l "$LOCATION" --sku Basic --admin-enabled false -o none
az acr login -n "$ACR"
IMAGE="$ACR.azurecr.io/suva-bger:$TAG"
docker build --target bundle -t "$IMAGE" .
docker push "$IMAGE"
# (no local Docker? `az acr build -r "$ACR" --target bundle -t "suva-bger:$TAG" .` builds in Azure instead;
#  it uploads the ~360 MB build context)

echo "== key vault $KV: LLM_API_KEY"
az keyvault create -g "$RG" -n "$KV" -l "$LOCATION" --enable-rbac-authorization true -o none
KV_ID=$(az keyvault show -n "$KV" --query id -o tsv)
ME=$(az ad signed-in-user show --query id -o tsv)
az role assignment create --role "Key Vault Secrets Officer" --assignee-object-id "$ME" \
  --assignee-principal-type User --scope "$KV_ID" -o none 2>/dev/null || true
if [ -n "${LLM_API_KEY:-}" ]; then
  tmp=$(mktemp); trap 'rm -f "$tmp"' EXIT; chmod 600 "$tmp"; printf %s "$LLM_API_KEY" > "$tmp"
  for i in 1 2 3 4 5 6; do   # RBAC propagation takes up to a few minutes
    az keyvault secret set --vault-name "$KV" -n llm-api-key --file "$tmp" -o none && break
    echo "   waiting for Key Vault permissions ($i)"; sleep 30
  done
  rm -f "$tmp"
elif ! az keyvault secret show --vault-name "$KV" -n llm-api-key -o none 2>/dev/null; then
  printf placeholder | az keyvault secret set --vault-name "$KV" -n llm-api-key --file /dev/stdin -o none
fi

echo "== storage $STORAGE: file share 'results' (durable review state)"
az storage account create -g "$RG" -n "$STORAGE" -l "$LOCATION" --sku Standard_LRS --kind StorageV2 \
  --min-tls-version TLS1_2 --allow-blob-public-access false -o none
SKEY=$(az storage account keys list -g "$RG" -n "$STORAGE" --query '[0].value' -o tsv)
az storage share create --account-name "$STORAGE" --account-key "$SKEY" -n results --quota 5 -o none
if [ "$(az storage file list --account-name "$STORAGE" --account-key "$SKEY" -s results --query 'length(@)' -o tsv)" = "0" ]; then
  # seed with the committed snapshot BEFORE the app starts (the app imports it into an empty DB)
  az storage file upload-batch --account-name "$STORAGE" --account-key "$SKEY" -d results -s results \
    --pattern '*.jsonl' -o none
  echo "   seeded from results/*.jsonl"
fi

echo "== container app $APP"
az deployment group create -g "$RG" -n "$APP" -f deploy/azure/main.bicep -o none -p \
  name="$APP" location="$LOCATION" image="$IMAGE" acrName="$ACR" keyVaultName="$KV" \
  storageAccountName="$STORAGE" llmName="$LLM_NAME" llmBaseUrl="$LLM_BASE_URL" externalIngress="$EXTERNAL"
URL=$(az deployment group show -g "$RG" -n "$APP" --query properties.outputs.url.value -o tsv)
echo "UI: $URL   (first start builds the DB: allow ~1 min; add sign-in before sharing it, see README)"
