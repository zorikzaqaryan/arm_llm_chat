# Operations and runbooks

## Health

- `GET /health/live` — process is up.
- `GET /health/ready` — `database`, `redis`, `vector_index`, `embedding`, `generator`,
  `generator_tokenizer` checks plus an aggregate `chat`. Status `degraded` means document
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
back them up separately. Qdrant can always be rebuilt: `api.cli rebuild-vectors`.

Restoring for real: stop the stack, restore `postgres.dump` with `pg_restore --clean` as the
migration user, extract `blobs.tar` into the `blobs` volume, start, then run `rebuild-vectors`.

## Changing components

| Change | Procedure |
|---|---|
| Generator model | Set `LLM_MODEL_BASE` (explicit tag) and the matching `LLM_TOKENIZER_REPO/REVISION`; run `model-init`; run `model-smoke` (local vs provider prompt tokens must match) and the evaluation with `--generate`; keep the old model for rollback. |
| Generator model (OpenRouter) | Compare with `./scripts/eval-qa.sh evaluate --generator-model <id>` ([evaluation.md](evaluation.md)); check `generator_tokens.provider_to_local_ratio_p50` ≈ 1.0 (the prompt budget uses the Qwen3.5 tokenizer, exact only for the Qwen3.5 family); then set `OPENROUTER_MODEL` in `.env` and run `./scripts/up-openrouter.sh`. |
| Ayb-0.5-9B | Do not assume an Ollama tag. Verify architecture, tokenizer, chat template and output first, or serve it with a Transformers/vLLM OpenAI-compatible server (`LLM_PROVIDER=openai_compatible`, `LLM_OPENAI_SUPPORTS_JSON_SCHEMA=true` only if verified). License is CC BY-NC 4.0. |
| Embedding model | Pause the worker; deploy the new embedding service; run `switch-embedding-profile --confirm` (creates a new immutable profile + collection, re-embeds all current chunks after re-counting tokens, then switches the workspace pointer); evaluate; old collection kept for rollback. |
| Chunking / extraction settings | Changing `CHUNK_*`, `OCR_*` or `PDF_EXTRACTOR` changes the processing fingerprint; use "Reindex" per document (new processing revision published through the normal version workflow). |
| Vector database | Implement `VectorIndex`; populate with `rebuild-vectors`; compare scoped search results before switching. |
| Lexical backend | Implement `LexicalIndex`; rebuild from `chunks.lexical_text`; re-run exact-ID and inflection evaluation items. |
| Fusion weights | `RRF_LEXICAL_WEIGHT` (0.3) and `LEXICAL_TRIGRAM_ENABLED` (false) take effect on API restart. Measure first with `./scripts/eval-qa.sh sweep`. |
| Blob storage | Copy with checksums, implement `BlobStore`, verify reads, keep the old data for the rollback window. |
| Authentication (OIDC) | Implement `IdentityProvider`; validate issuer/audience/signature/expiry; map roles server-side; revoke existing sessions. |
| Schema | `docker compose run --rm migrate` (Alembic, migration credential, never from API workers). |

## Capacity notes (measured on the development host)

- Example law, 37 pages: 144 chunks, 91–496 embedding tokens per chunk (limit 512), 48 chunks span
  two pages. Raw vector storage ≈ chunks × 1024 × 4 bytes (≈ 0.6 MB here).
- Armenian is ~3× more expensive in the Qwen tokenizer than in the ATE-2 tokenizer (79 vs 26
  tokens for a 110-character sentence). With 8,192 context, 1,024 output and 256 safety tokens,
  about five to six 360-token chunks fit; the packer drops/reduces the rest and records it.
- Consider `LLM_CONTEXT_TOKENS=16384` on hardware with enough memory; re-run `model-init`.
