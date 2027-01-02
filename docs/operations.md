# Operations and runbooks

## Local database UI (Adminer)

Optional, loopback only (never expose beyond this machine):

```bash
docker compose -f compose.yaml -f compose.debug.yaml up -d adminer
# open http://127.0.0.1:8081
```

Login: system **PostgreSQL**, server **postgres**, database **armchat**. Prefer user
`armchat_app` with `secrets/postgres_app_password.txt` for browsing app tables; use
`postgres` + `secrets/postgres_superuser_password.txt` only when you need superuser access.
Stop with `docker compose -f compose.yaml -f compose.debug.yaml stop adminer`.

## Health

- `GET /health/live` — process is up.
- `GET /health/ready` — `database`, `redis`, `vector_index`, `lexical_index` (only with
  `LEXICAL_PROVIDER=qdrant`), `embedding`, `generator`, `generator_tokenizer` checks plus an aggregate
  `chat`. `lexical_index=lexical_index_missing` means the keyword collection for the current encoder does
  not exist yet: run `rebuild-lexical` (below). Status `degraded` means document
  management works but chat does not (e.g. model missing); `unavailable` (503) means PostgreSQL is
  down. No URLs or secrets are returned.
- Embedding service `/health/ready` reports model, revision, dimensions and fingerprint.

## Jobs

Jobs live in PostgreSQL (`jobs`, `outbox_events`); Redis only transports job IDs.

| Symptom | Behaviour |
|---|---|
| Worker killed mid-job | Lease expires (`JOB_LEASE_SECONDS`); reconciliation re-queues; idempotent stages resume (extraction artifact reused, chunks/points deterministic). |
| Redis message lost | Jobs stuck in `queued` longer than `JOB_REQUEUE_AFTER_SECONDS` are re-published. |
| Transient error (embedding/Qdrant down) | Bounded exponential backoff with jitter, `JOB_MAX_ATTEMPTS` (3). |
| Parse error / unsupported file | Permanent failure with code and Armenian message; previous version stays live. |
| Document deleted during ingestion | Publication is fenced (tombstone + latest-version check); late vectors are removed. |
| Chat process died | Runs still `running` after `CHAT_RUN_STALE_SECONDS` become `failed/interrupted`. |

`docker compose run --rm api python -m api.cli metrics` prints queue age, job/page/answer
breakdowns and p50/p95 stage timings (no user identifiers).

Reconciliation is scheduled by the dispatcher every `RECONCILE_INTERVAL_SECONDS` (300). Most runs are
quick: they recover expired leases, re-publish lost messages, fail stale chat runs and enqueue due purges.
At most once per `RECONCILE_DEEP_INTERVAL_SECONDS` (86400), and on the first run after the dispatcher starts,
the run is deep (`payload.deep = true`). A deep run also scans Qdrant and the blob volume for orphans,
cleans staging, and applies retention:

| Data | Deleted when |
|---|---|
| Finished `reconcile`, `cleanup_version`, `purge_document` jobs (outbox events cascade) | finished more than `JOB_RETENTION_DAYS` (7) ago |
| Published outbox events | published more than `JOB_RETENTION_DAYS` ago |
| Expired or revoked sessions | ended more than `SESSION_RETENTION_DAYS` (30) ago |
| `ingest_version` jobs, audit events | never (document processing history; audit retention is a policy decision) |

Each reconcile job's `progress` records what it did (`deep`, `pruned_jobs`, `orphan_blobs`, ...).

### Ingest worker on demand

The `worker` service runs Celery with `--autoscale=1,0`. When idle only the Celery parent runs
(~70 MB). The ingest process, which loads Docling and Tesseract models worth several GB, is forked when a
job arrives, stays for the whole batch, and exits about 30 s after the queue is empty. Jobs are durable, so
the service can also be stopped entirely: uploads then wait as `queued` and are processed when it starts.
`STOP_WORKER_AFTER=1 ./scripts/ingest-folder.sh` starts the worker if needed, imports, waits, and stops it.
The dispatcher and `worker-maintenance` should keep running.

## Backups and restore

```bash
docker compose run --rm ops backup                      # /backups/<UTC stamp>/{postgres.dump,blobs.tar,manifest.json}
docker compose run --rm ops restore-verify --backup /backups/<stamp>
```

The manifest records SHA-256 of each file and an access matrix (user → readable documents).
`restore-verify` checks the checksums, restores into a separate scratch database and compares the
access matrix. Copy the `backups` volume off-host. Secrets (`./secrets`) are **not** included —
back them up separately. Qdrant can always be rebuilt: `api.cli rebuild-vectors` and `api.cli rebuild-lexical`.

Restoring for real: stop the stack, restore `postgres.dump` with `pg_restore --clean` as the
migration user, extract `blobs.tar` into the `blobs` volume, start, then run `rebuild-vectors` and
`rebuild-lexical`.

## Replace the corpus

`./scripts/reimport-docs.sh --dry-run`, then without the option: backup, clean-up, import with subfolders, check.
Options and what is kept: skill `armchat-reimport`. On a Mac, `--gpu` embeds on the GPU (about 27x faster, same
vectors); by hand: `./scripts/embed-host.sh start` and `stop` (back to the Docker service). While it is started,
search needs that host process too.

## Keyword index (Qdrant sparse)

With `LEXICAL_PROVIDER=qdrant` (default), keyword search uses a sparse-only Qdrant collection
`chunks_lexical_<fingerprint>` plus an exact-reference `ILIKE` branch in PostgreSQL. The fingerprint
covers the document-side encoder (`application/sparse.py`: `k1`, `b`, average length, prefix lengths,
stopwords, `SPARSE_VERSION`). Changing any of these starts a new, empty collection, and readiness reports
`lexical_index_missing` until it is filled. Ingestion keeps the collection in sync; cleanup, purge and
deep reconciliation remove stale points.

```bash
# Fill or repair (idempotent, ~1.5 s per 2,600 chunks; prints stale collections of older encoders):
docker compose -f compose.yaml -f compose.openrouter.yaml exec api python -m api.cli rebuild-lexical
# Start over: add --recreate
```

Deploying a change to the encoder, or switching from `postgres`:
1. Build the images.
2. Run `docker compose -f compose.yaml -f compose.openrouter.yaml run --rm api python -m api.cli rebuild-lexical`
   with the new image.
3. Run `./scripts/up-openrouter.sh`. Its readiness wait fails if step 2 was skipped.
4. Delete the collections listed as `stale_collections`.

Rollback: `LEXICAL_PROVIDER=postgres` and restart the API. FTS needs no collection, but ingestion stops
updating the Qdrant keyword index, so run `rebuild-lexical` before switching back.

## Changing components

| Change | Procedure |
|---|---|
| Generator model | Set `LLM_MODEL_BASE` (explicit tag) and the matching `LLM_TOKENIZER_REPO/REVISION`; run `model-init`; run `model-smoke` (local vs provider prompt tokens must match) and the evaluation with `--generate`; keep the old model for rollback. |
| Generator model (OpenRouter) | Compare with `./scripts/eval-qa.sh evaluate --generator-model <id>` ([evaluation.md](evaluation.md)); check `generator_tokens.provider_to_local_ratio_p50` ≈ 1.0; then set `OPENROUTER_MODEL` and the matching `LLM_TOKENIZER_*` in `.env`, run `model-init` if the tokenizer changed, and run `./scripts/up-openrouter.sh`. |
| Generator model + tokenizer pair | A generator is `LLM_MODEL` plus `LLM_TOKENIZER_REPO` / `LLM_TOKENIZER_REVISION` / `LLM_TOKENIZER_SUBFOLDER` (Qwen4: `tokenizer-compat`). The tokenizer only sizes prompts at question time: switching the pair needs no re-ingestion, no PostgreSQL change and no Qdrant rebuild. Qwen3.5, 3.6, 3.8 and 4 share the same vocabulary; their chat templates differ by 0–14 tokens per prompt (measured 2026-12-30). |
| Local HF generator (e.g. Ayb-0.5-9B) | See [Local Hugging Face generators](#local-hugging-face-generators) below. License for Ayb is CC BY-NC 4.0 (evaluation only). |
| Current Mac generator | Live chat and tests use Ollama `qwen3.6:27b` (`./scripts/up-mac.sh`). Do not point the API back at Ayb. |
| Embedding model | Pause the worker; deploy the new embedding service; run `switch-embedding-profile --confirm` (creates a new immutable profile + collection, re-embeds all current chunks after re-counting tokens, then switches the workspace pointer); evaluate; old collection kept for rollback. |
| Chunking / extraction settings | Changing `CHUNK_*`, `OCR_*` or `PDF_EXTRACTOR` changes the processing fingerprint; use "Reindex" per document (new processing revision published through the normal version workflow). Current pipeline: `armchunk-2` / `extract-2` (headings in source text, first-page titles, Docling tables on scanned pages). |
| Vector database | Implement `VectorIndex`; populate with `rebuild-vectors`; compare scoped search results before switching. |
| Lexical backend | `LEXICAL_PROVIDER=qdrant` (default) or `postgres` (FTS). Another engine: implement `LexicalIndex` + `LexicalStore`; rebuild from `chunks.lexical_text`; re-run exact-ID and inflection evaluation items. |
| Keyword encoder | Compare configurations with `./scripts/eval-qa.sh tune-sparse --config '{...}'` (temporary collections, no LLM cost); change the defaults in `application/sparse.py`; deploy as in "Keyword index" above. |
| Fusion weights | `RRF_LEXICAL_WEIGHT` (1.0) and `LEXICAL_TRIGRAM_ENABLED` (false, `postgres` provider and the reference branch) take effect on API restart. Measure first with kit retrieval / `kit-ablation`. |
| Blob storage | Copy with checksums, implement `BlobStore`, verify reads, keep the old data for the rollback window. |
| Authentication (OIDC) | Implement `IdentityProvider`; validate issuer/audience/signature/expiry; map roles server-side; revoke existing sessions. |
| Schema | `docker compose run --rm migrate` (Alembic, migration credential, never from API workers). |

## Local Hugging Face generators

Other agents (and humans) can run a gated or local Qwen3.5-family model as an OpenAI-compatible
generator, then measure answer accuracy against the same held-out set used for OpenRouter.

**Hard rule.** The generator architecture must stay **Qwen3.5-family**, and
`LLM_TOKENIZER_REPO` / `LLM_TOKENIZER_REVISION` must match **that checkpoint's tokenizer**. Prompt
budgets are counted with that tokenizer. Stock `Qwen/Qwen3.5-9B` is wrong for Ayb: Ayb adds 2,558
Armenian tokens (vocab ≈ 250k), so Armenian text needs about half as many tokens as with Qwen3.5.

### Ayb-0.5-9B (Metric AI)

Upstream card ([commit `7e12f5c`](https://huggingface.co/Metric-AI/Ayb-0.5-9B/commit/7e12f5c81a21173d8721b1bf46db2cd2409338ac)): Transformers + **vLLM ≥ 0.20**, thinking **off**.
License CC BY-NC 4.0 (evaluation only).

**NVIDIA (official):**

```bash
vllm serve Metric-AI/Ayb-0.5-9B --port 8000 --max-model-len 8192 \
  --enable-auto-tool-choice --tool-call-parser qwen3_coder
# Client: base_url=http://localhost:8000/v1, extra_body={"chat_template_kwargs":{"enable_thinking":false}}
```

Point the chat with `LLM_PROVIDER=openai_compatible`, `LLM_BASE_URL=http://…:8000`,
`LLM_MODEL=Metric-AI/Ayb-0.5-9B`, `LLM_OPENAI_SUPPORTS_JSON_SCHEMA=true`,
`LLM_OPENAI_EXTRA_BODY={"chat_template_kwargs":{"enable_thinking":false}}`, and pin
`LLM_TOKENIZER_REPO=Metric-AI/Ayb-0.5-9B` /
`LLM_TOKENIZER_REVISION=7e12f5c81a21173d8721b1bf46db2cd2409338ac`.

**Apple Silicon (this machine):** vLLM needs CUDA. Use MLX as the OpenAI-compatible stand-in:

```bash
.venv/bin/hf auth login   # gated repo
.venv/bin/hf download Metric-AI/Ayb-0.5-9B --local-dir .cache/ayb-0.5-9b
.venv/bin/python -m mlx_lm server --model .cache/ayb-0.5-9b --host 127.0.0.1 --port 8080 \
  --chat-template-args '{"enable_thinking":false}' --max-tokens 2048
# Seed the Ayb tokenizer into the Docker HF cache (api is offline to huggingface.co), then:
docker compose -f compose.yaml -f compose.mac-external.yaml -f compose.ayb-mlx.yaml up -d api
./scripts/agent/status.sh   # generator=openai_compatible, chat=ok
```

Do **not** import Ayb into Ollama for Armenian chat: Ollama's Qwen3.5 path does not use Ayb's
extended tokenizer and produces garbled Armenian (verified 2026-12-16). `scripts/import-hf-ollama.sh`
remains useful for stock Qwen3.5 tags only.

### Measure accuracy (Ayb / MLX)

```bash
EVAL_AYB_MLX=1 caffeinate -i -s ./scripts/eval-qa.sh evaluate \
  --dataset evaluation/datasets/generated/qa_fsm_laws_v1.jsonl \
  --split heldout --language hy \
  --out evaluation/results/local/qa_hy_heldout_ayb.json --concurrency 1
cp evaluation/results/local/qa_hy_heldout_ayb.{json,md} evaluation/results/
python3 scripts/agent/results_index.py
```

Switch back to OpenRouter with `./scripts/up-openrouter.sh` (restore tokenizer to `Qwen/Qwen3.5-9B`).

### For other coding agents

1. Prefer this runbook; on NVIDIA use vLLM as upstream documents, on Mac use MLX + `compose.ayb-mlx.yaml`.
2. Never paste HF tokens into chat; use `hf auth login` on the machine.
3. When switching to Ayb, change **both** the generator endpoint and `LLM_TOKENIZER_*` together.
4. Record before → after numbers in `docs/improvements.md` section 0 after a generator comparison.

## Capacity notes (measured on the development host)

- Example law, 37 pages: 144 chunks, 91–496 embedding tokens per chunk (limit 512), 48 chunks span
  two pages. Raw vector storage ≈ chunks × 1024 × 4 bytes (≈ 0.6 MB here).
- Armenian is ~3× more expensive in the Qwen tokenizer than in the ATE-2 tokenizer (79 vs 26
  tokens for a 110-character sentence). With 8,192 context, 1,024 output and 256 safety tokens,
  about five to six 360-token chunks fit; the packer drops/reduces the rest and records it.
- Consider `LLM_CONTEXT_TOKENS=16384` on hardware with enough memory; re-run `model-init`.
