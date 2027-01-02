---
name: armchat-deploy
description: Rebuilds the right Docker images and restarts the Armenian chat stack after code, compose or .env changes, then verifies health. Use after editing packages/, apps/, docker/, compose files or .env, or when the user asks to deploy, restart, rebuild or apply changes.
---

# Deploy changes to the running stack

Code is baked into images; editing files does nothing until the image is rebuilt.

## 1. Pick what to rebuild

| Changed | Rebuild | Restart |
|---|---|---|
| `packages/**`, `apps/api/**`, `apps/worker/dispatcher.py`, `prompts/**` | `api` (backend image) | api, dispatcher, worker-maintenance |
| ingestion code (`extract_*`, `chunking.py`, `jobs.py`, `apps/worker/celery_app.py`) | `api worker` | + worker |
| `apps/embedding/**` | `embedding` | embedding |
| `apps/ui/**` | `ui` | ui |
| `.env`, `compose*.yaml` only | none | services whose config changed |
| `evaluation/**` | none (mounted by `scripts/eval-qa.sh`) | none |

## 2. Run (current Mac mode)

```bash
docker compose -f compose.yaml -f compose.mac-external.yaml build api worker   # only the images you need
./scripts/up-mac.sh                   # recreates app services against host Ollama, waits until chat is ready
```

For embedding or ui: `docker compose -f compose.yaml -f compose.mac-external.yaml up -d --build embedding ui`.
If a migration was added: `docker compose run --rm migrate` before starting the api.
OpenRouter mode remains `./scripts/up-openrouter.sh` with `-f compose.openrouter.yaml`.

## 3. Verify

```bash
./scripts/agent/status.sh             # expect readiness "ok ... chat=ok" and the expected model
```

For retrieval or generation changes, also run a quick eval (skill `armchat-eval`). For job code, check
`./scripts/agent/dbq.sh jobs` and the next reconcile row in `status.sh`.

## Pitfalls

- `docker compose up -d api` without the Mac or OpenRouter override drops the live generator wiring.
- Containers older than the image keep old code; `status.sh` shows uptime per service.
- `./scripts/up-openrouter.sh` refuses to start without `OPENROUTER_API_KEY` in `.env`.
- Live chat on this Mac is `qwen3.6:27b`. Confirm that model in `status.sh` after a restart.
