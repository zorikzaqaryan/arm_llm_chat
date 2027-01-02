# Scaling to 300 GB (analysis, 2026-12-07)

What happens to this deployment at 300 GB, and what to change first. Numbers marked *measured* come from the
running stack. Projections extrapolate measured per-unit costs linearly and are estimates, not benchmarks.
The phased work plan built from this analysis, with status, effort and exit criteria per item, is in
[ROADMAP.md](../ROADMAP.md).

**Current corpus (2027-01-02):** 281 published documents, 10,535 chunks, 2,574 native pages, 85 OCR pages,
28 DOCX pages. Qdrant uses 877 MiB of a 1 GiB limit, with live dense + lexical collections of 10,535
points, a stale lexical collection of 8,611 points, and an empty `star_charts` collection. Live chat
answer time is dominated by local `qwen3.6:27b` generation (p50 ~84 s), not by search. The unit-cost
table below is still the 2026-12-07 measurement on 2,801 chunks unless a later note says otherwise.

## Measured unit costs

| Quantity | Value |
|---|---|
| PDF bytes per chunk | 18 KB (50.9 MB of published PDFs → 2,801 chunks, 1,060 pages) |
| PostgreSQL per chunk (heap + TOAST + indexes) | 6.4 KB. Text is stored three times: raw, retrieval and lexical, 2,731 chars against 861 raw. The trigram index is the largest index |
| Qdrant per point (1024-d float32 + HNSW + payload) | ~4.8 KB (computed); vectors in RAM, no quantization, `m=16` |
| Keyword search (PostgreSQL FTS, before 2026-12-07) | a typical question matches 71% of chunks (OR of terms and prefixes); ranking costs ~53 µs per matched row; 68–85 ms |
| Keyword search (Qdrant sparse + PostgreSQL references, current) | p50 6 ms, p95 15 ms (sparse 3 ms, reference `ILIKE` 3 ms) |
| Dense search (Qdrant) | 3–6 ms today |
| Query embedding | ~0.2 s (CPU) |
| Passage embedding | **0.8 passages/s** (CPU, 4 threads, ATE-2-large, ~360 tokens) |
| Ingestion | median 4.3 s/page, mean 11.9 s/page (one worker, CPU) |
| Container limits | Qdrant 1 GiB, PostgreSQL 1 GiB (`shared_buffers` 128 MB); parallel answers 8 in OpenRouter mode (was 1) |

## What 300 GB means

| | Today | 300 GB of PDFs | 300 GB inside Qdrant |
|---|---|---|---|
| Chunks (vectors) | 2.8k | ~16.5M | ~62M |
| Source PDFs | 51 MB | 300 GB | ~1.1 TB |
| Qdrant, float32 in RAM | <20 MB | ~80 GB RAM | 300 GB RAM |
| Qdrant, int8 quantized in RAM, originals on disk | | ~20 GB RAM + 70 GB disk | ~75 GB RAM + 250 GB disk |
| Qdrant, binary quantized in RAM | | ~5 GB RAM | ~15 GB RAM |
| PostgreSQL (chunks + pages) | ~20 MB | ~120 GB | ~450 GB |
| Ingestion, one CPU worker | ~3.6 h | ~300 days (median rate) | years |
| Embedding on this CPU | ~1 h | ~240 days | ~2.5 years |
| Embedding on one GPU (~500/s, estimate) | | ~9 h | ~35 h |

## Query latency as built, and where it breaks

| Step | Today | ~16.5M chunks, unchanged | After the changes below |
|---|---|---|---|
| Query embedding | 0.2 s | 0.2 s | 0.2 s (0.02 s on GPU) |
| Dense search | 5 ms | Qdrant hits OOM at its 1 GiB limit (~140k points ≈ 2.5 GB of PDFs). With enough RAM, 10–50 ms | 10–30 ms (int8 + rescoring) |
| Keyword search | 6 ms (was 68–85 ms with FTS) | FTS: ~10 min per question → 30 s statement timeout → chat fails with `search_unavailable`. Qdrant sparse: inverted-index search, grows with the postings of the query terms, not with the corpus | 10–50 ms |
| ACL re-check, neighbours | 5 ms | ~10 ms (primary-key/unique-index lookups) | same |
| LLM | 2–5 s | unchanged (prompt size is fixed by the token budget) | same |

Projected break points, extrapolating linearly:

- PostgreSQL FTS keyword search exceeds 1 s at ~25k chunks (~0.5 GB of PDFs). It hits the 30 s statement
  timeout at ~800k chunks (~15 GB of PDFs). It broke first; since 2026-12-07 it is replaced by Qdrant sparse
  search (`LEXICAL_PROVIDER=qdrant`, recommendation 1) — **done**; see [ROADMAP.md](../ROADMAP.md).
- **Next break:** Qdrant memory. The 2026-12-07 estimate was OOM at ~140k points (~2.5 GB of PDFs) with
  the 1 GiB container limit and float32-in-RAM. On 2027-01-02 the same limit was already at 877 MiB with
  10,535 live points plus a stale lexical collection. Treat quantization (roadmap item 2.1), leftover
  collection cleanup, and a higher memory cap as current work, not a future 2.5 GB problem.
- Ingestion and re-embedding on CPU become impractical beyond a few GB.

Dense vector search itself scales well. HNSW cost grows roughly logarithmically, and the `workspace_id` tenant
index plus the `knowledge_base_id` payload index keep filtered search fast.

## Recommendations, in order

1. **Take keyword ranking out of PostgreSQL. Done 2026-12-07** ([improvements.md](improvements.md), section 0,
   E). BM25-style sparse vectors are computed with the project's Armenian-aware tokenizer
   (`domain.text.words`) and searched with the same scope filters. PostgreSQL keeps canonical text, the ACL
   re-check and an exact-reference branch: selective `ILIKE` on article and law numbers using the trigram
   index. Measured: hybrid R@10 0.786 → 0.803, keyword p50 68 → 6 ms. Two deviations from the original plan:
   - The sparse vectors live in a dedicated collection, not in the dense collection, so they are rebuilt
     from PostgreSQL text without re-embedding and survive embedding-model switches.
   - Fusion stays client-side weighted RRF (lexical 0.3, references ×2), as measured, instead of
     server-side RRF.

   Remaining at scale:
   - Very common references (e.g. a year) make the `ILIKE` branch scan many rows. Cap it, or move references
     to keyword payload fields.
   - Drop the FTS `tsv` column and its GIN index once the postgres provider is retired.

   The documented alternative remains OpenSearch with its Armenian analyzer.
2. **Configure Qdrant for size.** Use int8 scalar quantization with `always_ram`, original vectors `on_disk`,
   and rescoring with oversampling 2. Raise the memory limit to ~24 GB for ~16M points. For ~60M points, use
   binary quantization (1024-d) with oversampling 3–4, or a 2–3 node cluster sharded by workspace. Re-check
   recall with `./scripts/eval-qa.sh sweep` after quantizing.
3. **Make ingestion parallel and GPU-backed.**
   - Use a GPU embedding service with batch size 64; this is the largest single gain.
   - Run several worker replicas. Leases and fencing already make this safe:
     `docker compose up -d --scale worker=N`, each with `--autoscale=1,0`.
   - Use a pdfium fast path for born-digital text pages and keep Docling for pages with tables or complex
     layout. Use the TableFormer FAST mode.
   - Deduplicate before ingesting (checksum plus near-duplicate detection).
   - Ingest one knowledge base at a time.
4. **PostgreSQL.**
   - Store text once: derive the retrieval text at index time and keep raw + lexical, saving ~35% of chunk storage.
   - Drop the trigram index if exact references move to FTS.
   - Give it 16 GB RAM (`shared_buffers` ≈ 4 GB, `effective_cache_size` ≈ 12 GB).
   - Partition `chunks` by workspace if there are many tenants.
5. **Concurrency.** Done for OpenRouter mode: 8 parallel answers (`OPENROUTER_MAX_CONCURRENCY`), giving 3.1×
   throughput. Next bottleneck under load: the single-threaded CPU embedding service (~0.2 s per query). Use a
   GPU or a second replica, plus 2+ API workers with a matching `DB_POOL_SIZE`.
6. **Retrieval quality with many more documents.** Enable the reranker on GPU for the top 30. Add metadata
   filters (document type, period, language), collapse near-duplicates, and keep questions scoped to the
   right knowledge base. Regenerate the Q&A dataset per knowledge base and track accuracy as the corpus grows.
7. **Operations.**
   - Back up PostgreSQL with `pg_basebackup` plus WAL archiving and Qdrant with per-collection snapshots, and
     use restic for blobs instead of the single `blobs.tar`.
   - In deep reconciliation, use Qdrant facet counts on `document_version_id` instead of scrolling every point.
   - Make `rebuild-vectors` resumable and parallel.
   - Add metrics exporters for PostgreSQL, Qdrant and the API.

## Target sizing for 300 GB of PDFs (single node)

16–32 vCPU, 64 GB RAM, 1–2 TB NVMe and one 24 GB GPU (for example an L4) for embeddings, Docling and the
reranker. Split: Qdrant ~24 GB RAM, PostgreSQL ~16 GB, API/UI/workers the rest. Disk: 300 GB blobs, ~30 GB
artifacts, ~90 GB Qdrant, ~120 GB PostgreSQL, plus backups. For 300 GB inside Qdrant (~60M vectors), plan 2–3
Qdrant nodes or binary quantization, and a dedicated search engine for keywords.
