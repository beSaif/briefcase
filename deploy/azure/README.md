# Deploying to Azure (Switzerland North)

> **Status:** written from the Azure documentation and tested only locally (same image, same start
> command, the snapshot round trip checked in Docker). It has **not** been run against a live Azure
> subscription. Expect to adjust names, quotas or API versions.

The app is one container: the FastAPI review UI, the batch pipeline and a SQLite DB. It has a single
runtime dependency, an OpenAI-compatible **Apertus v1.5** endpoint, configured by the three template
variables `LLM_NAME`, `LLM_BASE_URL` and `LLM_API_KEY`. Moving it to Azure therefore takes two pieces:

| Piece | Azure service | Files |
| --- | --- | --- |
| App (UI + API + pipeline) | **Azure Container Apps**: 1 replica, 1 vCPU / 2 GiB, image in Azure Container Registry | `main.bicep`, `deploy.sh` |
| `LLM_API_KEY` | **Key Vault** secret, read by the app's managed identity | `deploy.sh` |
| Durable review state (`results/*.jsonl`) | **Azure Files** share mounted at `/app/results` | `deploy.sh`, `main.bicep` |
| Apertus v1.5 | the CSCS/Keera gateway, **or** your own vLLM on an Azure GPU VM in Switzerland North | `vllm-cloud-init.yaml` |

All resources go in `switzerlandnorth` (Zurich), so the data stays in Switzerland. (Azure is a US
provider's cloud with a Swiss region, so whether that counts as "sovereign Swiss cloud" is Suva's
legal call. The same image also runs on a Swiss provider or on-premise, see `docs/architecture.md`.)

## How state is kept

SQLite must not run on a network share (SMB breaks its locking and WAL). So:

* the **DB lives on the replica's local disk** (`EmptyDir` at `/app/var`, about 0.6 GB). At start it is
  built from the decisions baked into the image (`--target bundle`) plus the `results/` share, in
  about 30 s;
* the **lawyers' work** (edited or approved summaries, relevance overrides, the feedback log) is
  written back to the share every 5 minutes and on shutdown (`suva run --serve --export-every 5`). A
  new replica imports it again. It never exports from an empty DB, so a bad start cannot wipe the share;
* hence **exactly one replica** (`minReplicas = maxReplicas = 1`). Edits made in the last few minutes
  before a hard crash can be lost; a graceful restart (new revision, scale event) loses nothing.

For a production setup with several replicas you would move the store to Azure Database for
PostgreSQL. That means replacing `suva.store`, which is out of scope for the hackathon.

## Deploy the app

Prerequisites: `az` CLI (logged in, Contributor + User Access Administrator on the subscription or
resource group, because the template creates role assignments), Docker, and `data/` downloaded as
described in the main README.

```bash
az login && az account set -s <subscription-id>
read -rs LLM_API_KEY && export LLM_API_KEY      # typed, not echoed, not stored in shell history
export LLM_BASE_URL=https://gateway.keera.ch/api/v1 LLM_NAME=apertus-v1-5-70b
deploy/azure/deploy.sh                           # prints the UI URL at the end
```

`deploy.sh` performs these steps, each one an idempotent `az` call:

1. resource group `suva-bger` in `switzerlandnorth`;
2. ACR (Basic). It builds `docker build --target bundle` (code, decisions and results snapshot in one
   image, ~720 MB) and pushes it. Without local Docker, use `az acr build --target bundle` instead;
3. Key Vault (RBAC mode) with the secret `llm-api-key`. The key is passed by file, never on a command
   line;
4. a storage account and the file share `results`, seeded with `results/*.jsonl` **only if it is empty**
   (so redeploying never overwrites the lawyers' edits; to publish a new snapshot, upload it
   deliberately with `az storage file upload-batch`);
5. `main.bicep`: Log Analytics, Container Apps environment, user-assigned identity (AcrPull and Key
   Vault Secrets User), and the container app with `LLM_API_KEY` as a Key Vault secret reference,
   `LLM_NAME` / `LLM_BASE_URL` as plain settings, startup and liveness probes on `/api/meta`.

To update the code: re-run `deploy.sh` (new image tag, then a new revision).
To change only the endpoint: `az containerapp update -g suva-bger -n suva-bger --set-env-vars LLM_BASE_URL=...`.

**Before anyone else gets the URL, add sign-in.** The UI itself has no authentication. Use the
Container Apps built-in authentication with Microsoft Entra ID (`az containerapp auth microsoft update
...`, or Portal → Authentication → Add identity provider). Alternatively set `EXTERNAL=false` to keep
the ingress internal to a VNet connected to Suva's network.

Running the batch pipeline in Azure (e.g. each quarter): `az containerapp exec -g suva-bger -n suva-bger
--command "suva run --pool q2-2026-decided --top 10"`. This writes to the same DB, and the export lands
on the share. New decisions have to come into the image (rebuild with the new `data/`).

**Troubleshooting (not verified):** if the app cannot write to the share (permission denied on
`/app/results`), the SMB mount's owner does not match the container user (uid 10001, gid 0). Add
`mountOptions: 'uid=10001,gid=0,dir_mode=0770,file_mode=0660'` to the `results` volume in `main.bicep`.

## Apertus v1.5 endpoint

**Option A, the CSCS/Keera gateway** (what the hackathon used): `LLM_BASE_URL=https://gateway.keera.ch/api/v1`,
`LLM_NAME=apertus-v1-5-70b`. Nothing else to deploy; inference runs at CSCS in Switzerland.

**Option B, your own weights on an Azure GPU VM** (no third-party inference; also the shape of an
on-premise or air-gapped install). The open weights come from Hugging Face
(`swiss-ai/Apertus-v1.5-70B`, or `-8B`) and are served by vLLM's OpenAI-compatible server under the
name the app expects:

| Model | Weights (bf16) | GPU suggestion | Azure size |
| --- | --- | --- | --- |
| Apertus-v1.5-70B | ~140 GB | 4 x A100 80 GB (2 x works with less KV cache) | `Standard_NC96ads_A100_v4` (`NC48ads` = 2 GPUs) |
| Apertus-v1.5-8B | ~16 GB | 1 x A100 80 GB | `Standard_NC24ads_A100_v4` |

`--max-model-len 65536` is needed: the analysis step sends up to 140,000 characters of judgement text
(about 40k tokens) plus instructions. GPU sizes are not available in every region and need quota.
Check before you start:

```bash
az vm list-skus -l switzerlandnorth --size Standard_NC --query "[].{name:name, restrictions:restrictions[0].reasonCode}" -o table
```

```bash
RG=suva-bger
# private VM in the same VNet as the Container Apps environment (no public IP)
az vm create -g $RG -n apertus-vllm -l switzerlandnorth --size Standard_NC96ads_A100_v4 \
  --image Canonical:0001-com-ubuntu-server-jammy:22_04-lts-gen2:latest --os-disk-size-gb 512 \
  --public-ip-address "" --vnet-name <vnet> --subnet <subnet> \
  --admin-username azureuser --generate-ssh-keys --custom-data deploy/azure/vllm-cloud-init.yaml
az vm extension set -g $RG --vm-name apertus-vllm --publisher Microsoft.HpcCompute --name NvidiaGpuDriverLinux
```

Edit `/etc/apertus/vllm.env` on the VM (or in the cloud-init file before creating it): a pinned
`vllm/vllm-openai` tag whose supported-models list includes Apertus, a `VLLM_API_KEY`, the
tensor-parallel size, and an `HF_TOKEN` if the weights require accepting the licence on Hugging Face.
Then point the app at it:

```bash
az containerapp update -g suva-bger -n suva-bger --set-env-vars LLM_BASE_URL=http://<vm-private-ip>:8000/v1 LLM_NAME=apertus-v1-5-70b
# and store the VLLM_API_KEY value as the Key Vault secret llm-api-key (az keyvault secret set --file ...)
```

For this to work, the Container Apps environment must be VNet-integrated (create it with
`infrastructureSubnetId`; the template's default environment is not). The alternative is AKS with a
GPU node pool and the same vLLM container, which fits better if Suva already runs AKS.

Air-gapped variant: `docker save` the `bundle` image and the vLLM image, copy the weights directory,
load everything on the isolated hosts, and set `HF_HUB_OFFLINE=1`. At runtime nothing leaves the
network.
