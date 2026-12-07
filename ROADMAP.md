# Roadmap: scaling to 300 GB of documents

Goal: serve chat over ~300 GB of PDF/DOCX documents with today's answer quality, answer time under ~5 s at
p95, and an initial import that takes weeks rather than years. The analysis behind every number here is in
[docs/scaling.md](docs/scaling.md). This file turns it into ordered, verifiable work. Read the analysis
first; it is not repeated here.

## Where we are (measured 2026-12-06/07)

The corpus today is 149 published documents: 50.9 MB of PDFs, 1,060 pages and 2,801 chunks. 300 GB is about
6,000 times larger, roughly 6.2M pages and 16.5M chunks. On the full 488-item test set, accuracy is 0.621,
fully correct answers 0.579, and answer time p50 2.6 s and p95 5.5 s
([docs/improvements.md](docs/improvements.md), section 0).

The stack breaks in this order as the corpus grows (linear extrapolation, see
[docs/scaling.md](docs/scaling.md)):

1. **Keyword search in PostgreSQL.** A typical question matches ~71% of chunks and ranking costs ~53 µs per
   matched row. It takes 85 ms today, passes 1 s at ~25k chunks (~0.5 GB of PDFs) and hits the 30 s
   statement timeout at ~800k chunks (~15 GB). Chat then fails with `search_unavailable`.
2. **Qdrant memory.** Vectors are float32 in RAM with no quantization (`QdrantVectorIndex.ensure_collection`
   creates them with `m=16` and nothing else), under a 1 GiB container limit (`compose.yaml`). It runs out
   of memory at ~140k points (~2.5 GB of PDFs).
3. **Ingestion throughput.** One CPU worker ingests at a median 4.3 s per page, and CPU embedding runs at
   0.8 passages/s. 300 GB would take ~300 days at the median rate, longer at the mean.

Dense vector search, the ACL re-check and the LLM step do not break: HNSW cost grows roughly
logarithmically, the re-check uses primary-key lookups, and the prompt size is fixed by the token budget.

## How to read this roadmap

Phases are ordered by break point. Do each phase before the corpus reaches its break point, and do every
item that changes what is stored (processing profile, schema, collection layout) **before** the bulk
import in Phase 3. Otherwise 300 GB has to be processed twice.

Effort: **S** is up to a day, **M** is 2–5 days, **L** is 1–3 weeks. Status: **done**, **in progress**,
**planned**.

Every retrieval or generation change follows the `armchat-retrieval-change` skill. These baselines from
[docs/improvements.md](docs/improvements.md) are the reference to compare against:

| Check | Command | Baseline |
|---|---|---|
| Retrieval recall (no LLM) | `./scripts/eval-qa.sh sweep` | hybrid R@10 0.786, MRR 0.466; dense R@10 0.771 |
| Answer quality | `./scripts/eval-qa.sh evaluate --split heldout --limit 100` | full set: accuracy 0.621, fully correct 0.579; 75 Armenian held-out questions: fully correct 0.573 |
| Answer time per step | `./scripts/agent/dbq.sh timings` | p50 2.6 s, lexical 85 ms, dense 3–6 ms |
| Container memory | `docker stats --no-stream` | Qdrant and PostgreSQL limits 1 GiB each |

The test corpus is too small to show the break points, so item 1.2 builds a scale benchmark. Items marked
"at 1M points" are verified with it.

## Phase 0: done

These changes are already deployed and measured.

| Change | Where | Effect |
|---|---|---|
| Trigram branch of keyword search off by default | `LEXICAL_TRIGRAM_ENABLED=false`, `adapters/db/lexical.py` | Keyword search 2.4 s → 85 ms with no recall loss |
| Weighted rank fusion, keyword weight 0.3 | `RRF_LEXICAL_WEIGHT`, `application/rag.rrf_fuse` | Hybrid R@10 0.697 → 0.771, answer p50 5.75 s → 3.32 s |
| Generator `qwen/qwen3.5-35b-a3b` | `OPENROUTER_MODEL` in `.env`, `compose.openrouter.yaml` | Full set: accuracy 0.527 → 0.621, wrong answers 78 → 25 |
| OpenRouter providers pinned | `OPENROUTER_PROVIDER_ORDER` in `compose.openrouter.yaml` | Held-out set: answer p95 18.5 s → 4.6 s |
| 8 parallel answers in OpenRouter mode | `OPENROUTER_MAX_CONCURRENCY` | 3.1× throughput (8 answers in 6.7 s instead of 20.9 s) |
| Ingest worker on demand | `compose.yaml` (`--autoscale=1,0`), `scripts/ingest-folder.sh` | Idle worker 67 MB; the ingest process exits ~36 s after the queue empties |
| Retention and quick/deep reconciliation | `JOB_RETENTION_DAYS`, `SESSION_RETENTION_DAYS`, `RECONCILE_DEEP_INTERVAL_SECONDS`; `application/jobs.py` | Job and outbox tables no longer grow forever; full scans run once a day |

The worker leases and fencing that make several ingest workers safe were also already in place.

## Phase 1: keyword search (before ~0.5 GB of PDFs, ~25k chunks)

This phase removes the first break point. Without it, answer time grows linearly with the corpus and chat
starts failing at ~15 GB.

### 1.1 Move keyword ranking into Qdrant (in progress)

- **What:** store BM25-style sparse vectors in a dedicated Qdrant collection, built with the project's
  Armenian-aware tokenizer (`domain.text.words`) and searched with the same `AuthorizedScope` filters as
  dense search. PostgreSQL keeps the canonical text, the ACL re-check and the exact-reference branch
  (selective `ILIKE` on article and law numbers, backed by the trigram index). A new setting
  `LEXICAL_PROVIDER=postgres|qdrant` selects the implementation, so the change can be rolled back.
- **Why:** this is the first break point. Keyword ranking in PostgreSQL costs ~53 µs per matched row, and
  most questions match most chunks.
- **Touches:** a new Qdrant keyword adapter next to `adapters/qdrant_index.py`; `adapters/settings.py`
  (`lexical_provider` is `Literal["postgres"]` today); `Container.lexical` in `adapters/wiring.py`; the
  indexing, delete and reconciliation paths in `application/jobs.py`; `cmd_rebuild_vectors` in
  `apps/api/cli.py`, which must rebuild the keyword collection as well; `.env.example`; tests under
  `tests/unit`, `tests/integration` and `tests/security`.
- **Effort:** L.
- **Verify:** run the sweep with both providers. Keyword-only and hybrid recall must not drop, and exact
  reference questions such as article numbers must still be found. Measure keyword p50 with
  `dbq.sh timings`, then at 1M points with the scale benchmark (1.2). The security tests must show that
  keyword search returns nothing outside the scope.
- **Exit criteria:** with `LEXICAL_PROVIDER=qdrant`, hybrid R@10 is at least 0.786, held-out fully correct
  answers are within noise of 0.573, and keyword search is ≤ 50 ms p95 at 1M points. `rebuild-vectors`
  restores both collections from PostgreSQL. The setting becomes the default only after all of this holds.

[docs/scaling.md](docs/scaling.md) proposed sparse vectors in the *same* collection as the dense vectors,
fused server-side in one Query API call. The implementation uses a dedicated collection instead, which
keeps keyword data independent of the embedding profile (changing the embedding model does not rebuild
keyword vectors) and keeps the weighted fusion in `RankFuser`. The cost is a second Qdrant request per
question. This is listed under open decisions.

### 1.2 Build a scale benchmark (planned)

- **What:** a script that loads synthetic chunks directly into PostgreSQL and Qdrant, bypassing
  extraction, at 100k, 1M and 5M points. Use two layouts: noise in the *same* knowledge base as the test
  documents (worst case for ranking), and noise in *other* workspaces (tests the tenant filters). Then run
  the existing question set against the real documents inside it. Noise can be real chunk vectors with
  small perturbations and shuffled real text, so that term statistics look realistic.
- **Why:** every break point in this roadmap is a linear extrapolation from 2.8k chunks. The exit criteria
  for Phases 1 and 2 need real measurements at size.
- **Touches:** a new script in `evaluation/` and a subcommand in `scripts/eval-qa.sh`. It must use a
  separate workspace or database and never touch production data.
- **Effort:** M.
- **Verify / exit:** the benchmark reproduces today's latency at 2.8k points and reports p50/p95 per
  retrieval step and recall@10 at each size.

### 1.3 Bound the PostgreSQL keyword query (planned, stopgap)

- **What:** in `PostgresLexicalIndex.search`, use AND semantics for multi-word queries (fall back to OR
  only when AND returns too few hits) and cap the number of candidates ranked.
- **Why:** keeps `LEXICAL_PROVIDER=postgres` usable as a fallback beyond ~0.5 GB, and protects against the
  30 s timeout until 1.1 is the default.
- **Touches:** `adapters/db/lexical.py`, `tests/unit/test_extraction_and_lexical.py`.
- **Effort:** S.
- **Verify / exit:** sweep keyword-only recall within 1 point of today; keyword p95 under 200 ms at 1M
  chunks in the scale benchmark.

### 1.4 Run dense and keyword retrieval in parallel (planned)

- **What:** the Haystack pipeline runs keyword search after query embedding and dense search, although the
  two are independent. Run the branches concurrently (a thread pool around the two retrievers, or Haystack
  `AsyncPipeline`).
- **Why:** saves min(embedding, keyword) per question, about 0.2 s.
- **Touches:** `adapters/haystack_rag.py` (`HaystackRagEngine`, `DenseRetriever`, `LexicalRetriever`).
- **Effort:** S–M.
- **Verify / exit:** identical sweep results; answer p50 at least 0.1 s lower.

## Phase 2: Qdrant and PostgreSQL sizing (before ~2.5 GB of PDFs, ~140k points)

This phase removes the second break point and fixes what is stored *before* the bulk import.

### 2.1 Quantize vectors and move originals to disk (planned)

- **What:** create collections with int8 scalar quantization (`always_ram`), original vectors and HNSW
  graph `on_disk`, and search with rescoring at oversampling 2. Add settings for the quantization mode
  (`none|int8|binary`) and oversampling, following the `armchat-add-setting` skill. New settings apply only
  to newly created collections, so migrate the existing collection with `switch-embedding-profile` or
  `rebuild-vectors`.
- **Why:** float32 in RAM needs ~80 GB at 16.5M points. int8 with originals on disk needs ~20 GB RAM plus
  ~70 GB disk.
- **Touches:** `QdrantVectorIndex.ensure_collection` and `QdrantVectorIndex.search` in
  `adapters/qdrant_index.py`, `adapters/settings.py`, `adapters/wiring.py`, `.env.example`.
- **Effort:** M.
- **Verify:** sweep before and after quantizing; dense p95 at 1M and 5M points in the scale benchmark;
  Qdrant memory with `docker stats`.
- **Exit criteria:** dense R@10 drops by at most 0.01 (from 0.771); dense search p95 ≤ 30 ms at 5M points;
  Qdrant RAM per point ≤ ~1.3 KB.

### 2.2 Add a large-deployment Compose override (planned)

- **What:** a `compose.large.yaml` override with Qdrant at ~24 GB, PostgreSQL at 16 GB with
  `shared_buffers` ≈ 4 GB and `effective_cache_size` ≈ 12 GB, and matching `work_mem` and
  `maintenance_work_mem`. Today PostgreSQL runs with the default `shared_buffers` of 128 MB.
- **Why:** both services are capped at 1 GiB in `compose.yaml`. At 16.5M chunks, PostgreSQL holds
  ~120 GB and Qdrant ~90 GB.
- **Touches:** a new compose override, `docs/operations.md`. Check with
  `docker compose -f compose.yaml -f compose.openrouter.yaml -f compose.large.yaml config --quiet`.
- **Effort:** S.
- **Exit criteria:** the stack starts and stays healthy with the override; there are no OOM kills during
  the 5M-point benchmark.

### 2.3 Store chunk text once (planned)

- **What:** each chunk stores raw, retrieval and keyword text (2,731 characters against 861 raw). Derive the
  retrieval text from raw text and section headings at embedding time instead of storing it. Once 1.1 is
  the default, decide whether the `tsv` column and its GIN index are still needed. The trigram index stays
  while the exact-reference branch uses it.
- **Why:** saves ~35% of chunk storage, about 40 GB of the ~120 GB PostgreSQL projection.
- **Touches:** a new migration in `migrations/sql/`, `adapters/db/tables.py`, `ChunkRepo` in
  `adapters/db/repositories.py` (`insert_many`, `retrieval_texts`), `application/chunking.py`,
  `cmd_rebuild_vectors`.
- **Effort:** M.
- **Verify / exit:** the derived retrieval text is byte-identical to the stored one for every current
  chunk, so vectors do not change; PostgreSQL bytes per chunk fall from 6.4 KB to ≤ 4.2 KB.

### 2.4 Make reconciliation proportional to change, not corpus size (planned)

- **What:** the deep reconciliation scrolls every Qdrant point (`QdrantVectorIndex.iter_version_ids`, 1,000
  points per request) to find orphan versions. Use Qdrant facet counts on `document_version_id` instead, and
  walk the blob tree incrementally.
- **Why:** at 16.5M points, the scroll alone is ~16.5k requests per deep run.
- **Touches:** `adapters/qdrant_index.py`, the deep reconciliation in `application/jobs.py`,
  `tests/unit/test_reconcile_schedule.py`, integration tests.
- **Effort:** S–M.
- **Exit criteria:** the deep run finishes in under 5 minutes at 5M points and finds the same orphans as
  the scroll on a seeded test.

## Phase 3: ingestion throughput (before the bulk import of 300 GB)

At today's rates the import takes about a year. This phase brings it to weeks. Item 3.0 comes first,
because the real document mix decides which of the other items matters most.

### 3.0 Profile a representative 1 GB sample (planned)

- **What:** ingest ~1 GB drawn at random from the real 300 GB and record, per page, the extraction route
  (native, OCR, Docling tables), time per stage, and duplicate rates by checksum and near-duplicate.
- **Why:** the mean of 11.9 s/page is three times the median of 4.3 s/page because a few chart-heavy
  reports took ~50 s/page. The share of such pages and of scanned pages in the real corpus changes the
  import time by up to 10×.
- **Touches:** no code; `scripts/ingest-folder.sh` and `./scripts/agent/dbq.sh jobs`.
- **Effort:** S (plus machine time).
- **Exit criteria:** a measured s/page split by route, which replaces the assumptions in the estimate
  below.

### 3.1 GPU embedding service (planned)

- **What:** build a CUDA variant of the embedding image (`docker/embedding.Dockerfile` installs CPU PyTorch
  wheels today), reserve the GPU for `embedding` in `compose.gpu.yaml` (today it only reserves it for
  Ollama), and set `EMBEDDING_DEVICE=cuda` and `EMBEDDING_BATCH_SIZE=64` on both the service and the
  client. The device is not part of the embedding fingerprint (`apps/embedding/main.py`), so existing
  vectors stay valid.
- **Why:** the largest single gain. CPU embedding is 0.8 passages/s, about 240 days for 16.5M chunks; one
  GPU at ~500/s (estimate) needs about 9 hours. It also removes the next bottleneck under chat load, the
  ~0.2 s single-threaded query embedding.
- **Touches:** `docker/embedding.Dockerfile`, `compose.gpu.yaml`, `.env.example`, `docs/operations.md`.
- **Effort:** M.
- **Verify:** embed a fixed set of 1,000 passages on CPU and GPU. Cosine similarity of each pair must be
  ≥ 0.999, and the sweep must be unchanged.
- **Exit criteria:** ≥ 300 passages/s sustained during ingestion.

### 3.2 Fast extraction path for born-digital pages (planned)

- **What:** route pages whose native text layer is good and which show no table or grid layout to pdfium
  text extraction. Keep Docling for tables and complex layouts, with TableFormer in `FAST` mode,
  `num_threads` equal to the worker's CPU limit, and a larger `docling_batch_pages`.
- **Why:** with embedding on GPU, extraction is the remaining cost: ~1 s/page at the median and ~8.6 s/page
  at the mean on CPU.
- **Touches:** `PdfExtractor` and `assess_native_text` in `adapters/extract_pdf.py`,
  `application/processing.py` (this changes the processing profile, so finish it before the bulk import),
  `adapters/settings.py`.
- **Effort:** M–L.
- **Verify:** compare chunk text on the current 149 documents with and without the fast path; the sweep
  and held-out evaluation must stay within noise; measure s/page by route.
- **Exit criteria:** native text pages take ≤ 0.3 s each; recall and accuracy unchanged.

### 3.3 Run several ingest workers (planned)

- **What:** `docker compose up -d --scale worker=N`, each worker with `--autoscale=1,0`, 4 CPUs and 6 GB.
  Leases and fencing already make this safe. On a 32 vCPU host, N = 5–6 leaves room for PostgreSQL and
  Qdrant.
- **Touches:** `compose.yaml` or `compose.large.yaml`; `DB_POOL_SIZE` if the API shares the database host.
- **Effort:** S.
- **Verify / exit:** pages per hour grows close to linearly from N = 1 to 2 to 4; no lease conflicts or
  duplicate chunks in `dbq.sh jobs`.

### 3.4 Remove duplicates before importing (planned)

- **What:** exact duplicates by checksum already exist (`DocumentRepo.find_duplicate`). Add near-duplicate
  detection (MinHash over chunk shingles, similarity ≥ 0.9) and either skip the copy or mark the older one
  superseded.
- **Why:** saves import time in proportion to the duplicate rate, and the model already reports false
  "contradictions" between copies in today's corpus ([docs/improvements.md](docs/improvements.md), 2.5).
- **Touches:** `application/jobs.py` (ingestion), `adapters/db/repositories.py`, a migration for signatures.
- **Effort:** M.
- **Exit criteria:** the known duplicate pairs in today's corpus (`Law on FSM.pdf` and its copies) are
  detected, with no false positives on the rest.

### 3.5 Bulk-load mode and resumable rebuilds (planned)

- **What:** during the initial import, upsert to Qdrant in large batches with HNSW indexing deferred
  (raise `indexing_threshold`, then restore it and let the optimizer build the graph). Make
  `rebuild-vectors` and `switch-embedding-profile` resumable from a checkpoint and parallel.
- **Why:** a rebuild of 16.5M points on GPU takes ~9 hours, and today it restarts from zero after any
  failure.
- **Touches:** `cmd_rebuild_vectors` and `cmd_switch_embedding_profile` in `apps/api/cli.py`,
  `adapters/qdrant_index.py`, `docs/operations.md`.
- **Effort:** M.
- **Exit criteria:** a rebuild interrupted halfway resumes without re-embedding finished chunks, and the
  final point count equals the indexed chunk count in PostgreSQL.

Import one knowledge base at a time, so each can be published, checked and evaluated before the next
starts.

## Phase 4: large-scale operations and multiple nodes

Do these before 300 GB is in production use. Items 4.5 and 4.6 are needed only if the data reaches ~60M
vectors (300 GB of extracted text rather than PDFs) or many tenants.

### 4.1 Backups that work at size (planned)

- **What:** replace the single `pg_dump` plus `blobs.tar` backup with `pg_basebackup` and WAL archiving for
  PostgreSQL, per-collection Qdrant snapshots, and restic (encrypted, incremental) for blobs. Keep
  `restore-verify` and its access-matrix check.
- **Why:** a full dump of ~120 GB and a 300 GB tar per backup are too slow and too large to keep several of.
- **Touches:** `cmd_backup` and `cmd_restore_verify` in `apps/api/cli.py`, `compose.yaml` (WAL archive
  volume), `docs/operations.md`, `docs/security.md` (backups are as sensitive as the documents).
- **Effort:** M.
- **Exit criteria:** a timed restore drill on the full data with a documented recovery point and recovery
  time.

### 4.2 Metrics (planned)

- **What:** exporters for PostgreSQL, Qdrant (`/metrics`) and the API (per-step latency, error codes,
  queue length), reachable only on the internal `backend` network.
- **Touches:** compose files, `apps/api`, `docs/operations.md`, `docs/security.md`.
- **Effort:** M.
- **Exit criteria:** dashboards and alerts for answer p95, `search_unavailable` rate, queue depth, and
  Qdrant and PostgreSQL memory.

### 4.3 Scale out the API (planned)

- **What:** run 2 or more API workers with a matching `DB_POOL_SIZE` (default 5), and a second embedding
  replica if there is no GPU.
- **Touches:** `compose.yaml`, `.env.example`.
- **Effort:** S.
- **Exit criteria:** under 8 concurrent questions, answer p95 rises by less than 1 s compared with a single
  question.

### 4.4 Partition chunks by workspace (planned, only with many tenants)

- **What:** partition the `chunks` table by `workspace_id`.
- **Touches:** a migration, `adapters/db/tables.py`, `ChunkRepo`.
- **Effort:** L.
- **Exit criteria:** ACL re-check and neighbour loading stay at ~10 ms; vacuum and index builds run per
  partition.

### 4.5 Qdrant beyond one node (planned, only at ~60M vectors)

- **What:** either binary quantization (1024-d) with oversampling 3–4 on one node (~15 GB RAM at 60M
  points), or a 2–3 node Qdrant cluster sharded by workspace.
- **Touches:** `adapters/qdrant_index.py`, deployment.
- **Effort:** L.
- **Exit criteria:** the same recall and latency targets as 2.1, at 60M points in the scale benchmark.

## Quality track (runs alongside Phases 2–4)

With 6,000 times more documents, each question has many more plausible but wrong passages. Today's accuracy
was measured on 149 documents and will not hold without these items.

- **Reranker on GPU (planned, M).** `bge-reranker-v2-m3` is implemented but off (`RERANKER_ENABLED`). Enable
  it for the top 30 candidates on GPU and measure with the sweep and held-out evaluation. Touches
  `apps/reranker/main.py`, `adapters/reranker.py`, `RerankStep` in `adapters/haystack_rag.py`. Exit:
  higher R@5 and accuracy, with rerank time ≤ 300 ms.
- **Metadata filters (planned, M–L).** Filter by document type, period and language, as Qdrant payload
  indexes and API fields, always intersected with the server-built `AuthorizedScope`. Touches
  `contracts/v1.py`, `adapters/qdrant_index.py`, the keyword adapter, `apps/ui/app.py`.
- **Collapse near-duplicates in results (planned, S).** Uses the signatures from 3.4.
- **Per-knowledge-base test sets (planned, S each).** Regenerate the Q&A dataset per knowledge base with
  `evaluation/qa_generate.py` and track accuracy as the corpus grows. Add hand-written questions for exact
  references, which the generated set under-represents.

## Target hardware and import time

Single node for 300 GB of PDFs ([docs/scaling.md](docs/scaling.md), target sizing):

| Resource | Size | Main consumers |
|---|---|---|
| CPU | 16–32 vCPU | ingest workers (4 each), PostgreSQL, API |
| RAM | 64 GB | Qdrant ~24 GB, PostgreSQL ~16 GB, the rest for API, UI and workers |
| GPU | one 24 GB card, for example an L4 | embeddings, reranker, Docling |
| Disk | 1–2 TB NVMe | blobs 300 GB, artifacts ~30 GB, Qdrant ~90 GB, PostgreSQL ~120 GB, plus backups |

The generator stays on OpenRouter. Its cost depends on the number of questions (~$0.79 per 1,000), not on
corpus size, because the prompt budget is fixed.

### Rough import time for 300 GB

This estimate uses today's corpus ratios: ~48 KB of PDF per page and 2.64 chunks per page, so ~6.2M pages
and ~16.5M chunks. At 0.8 passages/s, CPU embedding accounts for ~3.3 s of the 4.3 s median per page.
Extraction is therefore ~1 s/page at the median and ~8.6 s/page at the mean.

| Setup | Embedding | Extraction | Total wall clock |
|---|---|---|---|
| Today: one CPU worker | ~240 days | 72–620 days | ~10 months to ~2.4 years |
| GPU embedding (3.1), one worker | ~9 h | 72–620 days | 2.5 months to 1.7 years |
| GPU embedding, 6 workers (3.3) | ~9 h | 12–104 days | 2 weeks to 3.5 months |
| GPU embedding, 6 workers, fast path (3.2) | ~9 h | 5–33 days | **1–5 weeks** |

Assumptions: 70% of pages are born-digital text that the fast path handles at ~0.2 s/page, and the other
30% keep today's rates. Embedding at ~500 passages/s on one GPU is an estimate, not a benchmark. The lower
bound uses the median page time and the upper bound the mean. Docling on GPU, deduplication (3.4) and
Qdrant bulk-load mode (3.5) would shorten this further but have not been measured. Item 3.0 replaces these
assumptions with measured numbers.

## Risks and open decisions

- **Keyword engine: Qdrant sparse vectors or OpenSearch.** Qdrant (1.1) adds no new service and reuses the
  same filters, but its tokenization is only what `domain.text.words` does: no stemming, which today means
  "claims" does not match "claim". OpenSearch has a ready Armenian analyzer and mature BM25, but it is
  another stateful service that would need its own copy of the ACL filters, backups and monitoring
  ([docs/architecture.md](docs/architecture.md) lists it as the alternative). Decision rule: keep Qdrant if
  1.1 meets its exit criteria at 1M points in the scale benchmark.
- **Same or dedicated collection for sparse vectors.** A dedicated collection (the current implementation)
  is independent of embedding-model changes and keeps weighted fusion in the application. One shared
  collection would allow a single Query API call with server-side fusion. Revisit only if the extra
  request shows up in latency.
- **Term statistics across tenants.** If BM25 weights (IDF) are computed over the whole collection, one
  workspace's documents change ranking in another. That skews ranking and is in principle a weak signal
  about other tenants' content. Options are per-workspace collections or per-workspace statistics kept in
  PostgreSQL. Decide before a second tenant has real data, and record the decision in
  [docs/security.md](docs/security.md).
- **Quantization recall.** int8 usually loses little recall, but binary quantization of this Armenian
  embedding model is unproven. Both need the sweep, and binary also needs oversampling 3–4, which costs
  latency.
- **Unknown document mix.** The import estimate can vary by 10× with the share of scanned and chart-heavy
  pages. Item 3.0 resolves this cheaply before buying hardware.
- **Ingesting twice.** Items 2.1, 2.3 and 3.2 change what is stored. If they land after the bulk import,
  the import has to be repeated. Freeze the processing profile and collection layout first.
- **Answer quality at size.** Accuracy measured on 149 documents may drop with many more similar
  documents. The quality track and per-knowledge-base test sets are how we find out early.
- **Cost and data handling.** A GPU host is the main new cost. More documents also means more excerpts sent
  to OpenRouter. Its egress and data-collection settings in [docs/security.md](docs/security.md) still
  apply, and should be reviewed again if the new documents are more sensitive.
