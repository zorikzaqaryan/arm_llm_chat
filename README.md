# Armenian Document Chat

Private, self-hosted chat over Armenian PDF and Word documents. Answers are written in Armenian,
grounded only in authorized uploaded documents, and every answer paragraph cites its sources
(document, physical page or DOCX paragraph, excerpt, page preview, authenticated download).

All application code is Python: FastAPI API, Celery workers, Streamlit UI, a separate embedding
service, PostgreSQL (canonical state + exact-reference search), Qdrant (rebuildable vector and keyword index), Redis
(transport and limits) and local Ollama inference. No cloud model or OCR API is ever called.

- Architecture and decisions: [docs/architecture.md](docs/architecture.md); diagrams: [docs/architecture-diagrams.md](docs/architecture-diagrams.md)
- Q&A accuracy harness: [docs/evaluation.md](docs/evaluation.md); latest review and recommendations: [docs/improvements.md](docs/improvements.md)
- Security, privacy and deletion limits: [docs/security.md](docs/security.md)
- Operations, backups, migrations and runbooks: [docs/operations.md](docs/operations.md)
- What was actually verified, with measured numbers: [docs/verification-report.md](docs/verification-report.md)
- AI coding agents: start with [AGENTS.md](AGENTS.md) (code map, helper scripts, skills, invariants)

## Requirements

- Docker Engine / Docker Desktop with Compose v2.24+.
- Memory: the Compose default generator `qwen3.5:9b` (Q4_K_M, ~6.6 GB) plus the embedding model (~2.3 GB),
  Docling worker and databases need **≥16 GB available to Docker**. With 8 GB the generator cannot
  load next to the other services. The current Mac stack uses native Ollama `qwen3.6:27b`, which needs
  more host memory than the 9B default.
- Disk: ~25 GB for images, models and caches, plus your documents.
- Network access only during image build and `model-init`. Runtime services sit on an internal
  Docker network without outbound internet.

## First start (CPU, fully containerized)

```bash
cp .env.example .env                 # non-secret settings; review LLM_TIMEOUT_SECONDS for CPU hosts
./scripts/init-secrets.sh            # random DB passwords in ./secrets (git-ignored)
docker compose config --quiet
docker compose build
docker compose up -d postgres qdrant redis ollama
docker compose run --rm migrate      # Alembic, with the separate migration credential
docker compose run --rm model-init   # downloads pinned models, creates armenian-chat-v1, writes manifest
docker compose run --rm api python -m api.cli bootstrap-manager --username manager
docker compose up -d api worker worker-maintenance dispatcher embedding ui
docker compose ps
```

Open <http://127.0.0.1:8501> and log in as the manager. The UI is bound to localhost only.

`bootstrap-manager` prompts for the password (twice, min. 12 characters) and refuses to run a
second time. For unattended setups pass a one-time file instead and delete it afterwards:
`docker compose run --rm -v "$PWD/secrets/bootstrap_password.txt:/run/secrets/pw:ro" api python -m api.cli bootstrap-manager --username manager --password-file /run/secrets/pw`.

Equivalents to the spec's command names: `python -m app.cli` is `python -m api.cli`; the
maintenance queue runs in its own `worker-maintenance` service so OCR never blocks cleanup jobs.

### CPU performance expectations (measured, not promised)

On an Apple M1 Max with Docker Desktop (10 vCPU, CPU only) a 37-page native-text PDF indexed in
about 5 minutes, retrieval takes ~0.5 s, and a full answer with ~6,900 prompt tokens took 7–8
minutes because long-prompt evaluation runs at roughly 15 tokens/s on CPU. Set
`LLM_TIMEOUT_SECONDS=600` (or higher) on CPU-only hosts. Use the GPU mode or `./scripts/up-mac.sh`
(Mac native Ollama) for interactive speed. Current Mac measurements with `qwen3.6:27b` are about
67–84 s per answer.

## Deployment modes

| Mode | Command | Notes |
|---|---|---|
| CPU, all Docker (reference) | `docker compose ...` | Works without GPU; slow generation. |
| Linux + NVIDIA | `docker compose -f compose.yaml -f compose.gpu.yaml ...` | Requires NVIDIA driver + Container Toolkit. Verify with `docker compose -f compose.yaml -f compose.gpu.yaml exec ollama ollama ps` (PROCESSOR = GPU). **Not verified on the development host (no NVIDIA GPU).** |
| Mac, native Ollama (optional) | `./scripts/up-mac.sh` / `./scripts/down-mac.sh` | Explicit departure from full containerization for Metal acceleration (Docker's Ollama container gets no Apple GPU). Requires `brew install ollama`. The script starts Ollama as a LaunchAgent (`~/Library/LaunchAgents/com.armchat.ollama.plist`, `127.0.0.1` only, `OLLAMA_NO_CLOUD=1`, kept alive and started at login), waits until it answers, provisions the model if missing, stops the bundled Ollama container, starts the app with `compose.mac-external.yaml`, and waits until chat is ready. Measured: ~30–35 s per answer on M1 Max (100% GPU). |

**Qdrant dashboard (optional, debugging only).** Qdrant is private by default (internal network, no
published port). To browse collections at <http://localhost:6333/dashboard>, add the
`compose.debug.yaml` override, which publishes port 6333 on `127.0.0.1` only (Qdrant has no API key):
`docker compose -f compose.yaml [-f compose.mac-external.yaml] -f compose.debug.yaml up -d --no-deps qdrant`.
Any later `up` without the override (including `./scripts/up-mac.sh`) makes Qdrant private again;
`docker compose up -d --no-deps qdrant` does so explicitly.

## Everyday use

- **Manager**: create knowledge bases, upload PDF/DOCX (≤50 MiB, ≤500 pages, ≤10 files per batch),
  review low-quality OCR pages (page image next to extracted text, OCR retry with other DPI or
  languages), create users and grant clients access to specific knowledge bases.
- **Client**: chat with the knowledge bases granted to them; no upload or administration.
- Answers show `[S1]` markers; expand "Աղբյուրներ" for excerpts, page previews and downloads.
- **Timings** (managers): each answer has a "Ժամանակներ" panel with the time spent per step (embedding,
  Qdrant search, PostgreSQL search, access check, LLM split into load / prompt / generation, …), and the
  "Արագագործություն" page shows p50/p95 per step. API: `timings` on messages and
  `GET /api/v1/chat-runs/{id}`, summary at `GET /api/v1/metrics/chat-latency?hours=24`; each run also logs
  one `chat_timings` JSON line. Only durations are recorded, never questions or answers.
- "Բավարար ապացույց չի գտնվել" means the selected documents do not contain the answer; it is
  distinct from "service unavailable" errors.

## Operator commands (inside containers)

| Purpose | Command |
|---|---|
| Real model smoke test (fixed evidence) | `docker compose run --rm api python -m api.cli model-smoke` |
| Ingest smoke test | `docker compose run --rm -v "$PWD/pdf_examples:/in:ro" api python -m api.cli ingest-smoke --username manager --file /in/<file>.pdf` |
| End-to-end HTTP smoke | `docker compose run --rm -v "$PWD/secrets/bootstrap_password.txt:/run/secrets/pw:ro" api python -m evaluation.e2e_smoke --username manager --password-file /run/secrets/pw --kb "<KB>" --question "..."` |
| Retrieval diagnostic (no generation) | `docker compose run --rm api python -m api.cli retrieval-diagnostic --username manager --question "..."` |
| Operational metrics | `docker compose run --rm api python -m api.cli metrics --hours 24` |
| Evaluation | `docker compose run --rm -v "$PWD/evaluation:/eval:ro" -v "$PWD/evaluation/results/local:/results" api python -m evaluation.runner --dataset /eval/datasets/pilot_law_ho63n_v1.jsonl --username manager --out /results/run.json [--generate]` |
| Q&A test cases from indexed documents (OpenRouter) | `./scripts/eval-qa.sh generate --out evaluation/datasets/generated/qa_v1.jsonl --per-doc 2 --languages hy,en` |
| Q&A accuracy run (real RAG + LLM judge) | `./scripts/eval-qa.sh evaluate --dataset evaluation/datasets/generated/qa_v1.jsonl --out evaluation/results/local/qa_v1.json [--limit N] [--generator-model M]` |
| Retrieval fusion sweep (no LLM calls) | `./scripts/eval-qa.sh sweep --dataset evaluation/datasets/generated/qa_v1.jsonl --out evaluation/results/local/sweep.json` |
| Backup | `docker compose run --rm ops backup` |
| Restore verification (isolated DB) | `docker compose run --rm ops restore-verify --backup /backups/<stamp>` |
| Rebuild vector index from PostgreSQL | `docker compose run --rm api python -m api.cli rebuild-vectors` |
| Switch embedding model (runbook) | `docker compose run --rm api python -m api.cli switch-embedding-profile --confirm` |
| Purge deleted documents now | `docker compose run --rm api python -m api.cli purge-deleted` |
| Reset a user's password | `docker compose run --rm api python -m api.cli reset-password --username <name>` |

## Tests

```bash
uv sync --extra api --extra ui --extra worker --group dev   # local: unit + UI AppTest
uv run pytest tests/unit tests/e2e/test_ui_apptest.py
docker compose -f compose.test.yaml build tests              # integration + security, real PG/Qdrant/Redis/Tesseract
docker compose -f compose.test.yaml run --rm tests pytest -q tests/unit tests/integration tests/security tests/e2e
docker compose -f compose.test.yaml down -v
uv run ruff check packages apps evaluation tests && uv run mypy
```

Integration and security tests use real PostgreSQL, Qdrant, Redis and Tesseract; only the embedding
and generation models are replaced by deterministic fakes (`tests/fakes.py`). Real-model checks are
the `model-smoke`, `e2e_smoke` and `evaluation.runner --generate` commands above.

## Repository layout

| Path | Contents |
|---|---|
| `apps/api` | FastAPI app, routes, dependency wiring, operator CLI |
| `apps/worker` | Celery entrypoint, outbox dispatcher, model-init |
| `apps/embedding` | Embedding/tokenization service |
| `apps/ui` | Streamlit UI and typed API client |
| `apps/reranker` | Optional reranker service (disabled by default) |
| `packages/domain` | Entities, scope objects, ports, errors, Armenian text utilities |
| `packages/application` | Use cases: auth, authorization, documents, jobs, chunking, RAG logic, chat |
| `packages/adapters` | PostgreSQL, Qdrant, Ollama, Haystack, Docling/Tesseract, blobs, Celery, Redis |
| `packages/contracts` | Versioned Pydantic API contracts |
| `migrations/` | Alembic + SQL schema |
| `prompts/` | Versioned Armenian prompts |
| `config/` | Image manifest; `config/generated/model-manifest.json` written by model-init |
| `docker/` | Dockerfiles, PostgreSQL init script |
| `tests/` | unit, integration, security, e2e, fixture builder |
| `evaluation/` | Dataset schema, pilot dataset, runner, e2e smoke |
| `docs/` | Architecture, security, operations, verification report |
