# Roadmap: scaling to 300 GB of documents

Goal: serve chat over ~300 GB of PDF/DOCX documents with today's answer quality, answer time under ~5 s at
p95, and an initial import that takes weeks rather than years. The analysis behind every number here is in
[docs/scaling.md](docs/scaling.md). This file turns it into ordered, verifiable work. Read the analysis
first; it is not repeated here.

Current answer-quality and evaluation work lives in [evaluation/EVAL_ROADMAP.md](evaluation/EVAL_ROADMAP.md)
and [docs/improvements.md](docs/improvements.md) section 0. Do not use the 2026-12-16 corpus or OpenRouter
numbers below as the live baseline.

Downloadable flow diagrams: [docs/diagrams/](docs/diagrams/).

## Where we are (refreshed 2027-01-02)

Live stack, Mac native Ollama: **281 published documents**, **10,535 chunks**, generator **`qwen3.6:27b`**,
prompt **v3**. Active knowledge bases: `Բանկային գործունեություն` (78), `Գործարար Սովորույթներ` (13),
`Նախադեպեր` (190). Six same-text regulation copies stay unpublished. Chunk embedding tokens: p50 300,
p95 452, max 501, **0 chunks > 512**.

Headline Armenian answer quality on local `qwen3.6:27b`, measured 2027-01-01 **before** the later lookup
and ԱՊՊԱ search fixes, and **not rerun** after them:

| Set | Items | Score | Critical | All evidence in prompt | p50 s |
|---|---:|---:|---:|---:|---:|
| scenarios | 65 | 0.869 | 0 | 0.825 | 67.4 |
| fresh_client (held-out) | 61 | **0.672** | **9** | 0.679 | 71.0 |

Lookup is a search diagnostic, not client quality. Random 200 Armenian lookup e2e on 2027-01-02: **0.927**,
2 critical, hybrid evidence recall@10 0.915. Live chat timings over the last 7 days: LLM generate p50
**84 s**; retrieval stays in tens of milliseconds. The old ~5 s p95 target is an OpenRouter / hosted-model
number, not the current Mac 27B path.

300 GB is still about 6,000 times larger than the original 51 MB / 2,801-chunk corpus, roughly 6.2M pages
and **16.5M chunks**. The current 10.5k-chunk index is larger than that first measurement and already
presses the 1 GiB Qdrant limit (see below).

The stack used to break in this order. **Item 1 is done**; the remaining order is:

1. ~~**Keyword search in PostgreSQL.**~~ **Done (2026-12-07):** sparse keyword index in Qdrant + PostgreSQL
   exact references. First break point removed for the default provider.
2. **Qdrant memory (now the first remaining break).** Vectors are still float32 in RAM with no
   quantization under a 1 GiB container limit. On 2027-01-02 Qdrant used **877 MiB / 1 GiB** with 10,535
   live points, a stale lexical collection of 8,611 points, and an empty `star_charts` collection. The
   earlier ~140k-point / ~2.5 GB PDF estimate is no longer a safe remaining-headroom figure.
3. **Ingestion throughput.** One CPU worker: median 4.3 s/page on the old corpus; CPU embedding 0.8
   passages/s. 300 GB would take ~300 days at the median rate without Phase 3. One 41-page regulation
   ingest failed on 2026-12-31 with `embedding_unavailable` after ~11.6 h.

Dense search, the ACL path and the LLM step do not break at the same rate: HNSW grows roughly
logarithmically, ACL uses scoped Qdrant filters then primary-key re-checks in PostgreSQL, and the prompt
size is fixed by the generator tokenizer budget.

### Already true (do not re-plan as open P0 work)

Verified against the live stack and code on 2027-01-02:

| Concern from external review | Status in this repo |
|---|---|
| ATE-2 **512-token** embedding truncation | **Handled.** Chunker uses the ATE-2 tokenizer; `CHUNK_TARGET_TOKENS=360`, overlap 48, hard cap = model max. Live chunks: p50 300, p95 452, **max 501**, **0 chunks > 512**. |
| Search-all-then-filter ACL (clients get empty results) | **Not our design.** Server-built `AuthorizedScope` filters Qdrant (`workspace_id` tenant index + `knowledge_base_id`, optional `document_id`) **before** ranking; PostgreSQL re-checks and loads text. |
| Hybrid dense + keyword search | **Done.** Dense + Qdrant sparse + exact refs, RRF lexical weight **1.0**. |
| Qdrant rebuildable from PostgreSQL | **Done in spirit.** Deterministic point ids, embedding profiles, `rebuild-vectors` / `rebuild-lexical`, outbox + leases. Strengthen resumability in 3.5. |
| Replace Qdrant with **pgvector-only** | **Rejected for the 300 GB target.** Fine for small apps; keep Qdrant for independent scaling, sparse hybrid and quantization. |

## How to read this roadmap

Phases are ordered by break point. Do each phase before the corpus reaches its break point, and do every
item that changes what is stored (processing profile, schema, collection layout) **before** the bulk
import in Phase 3. Otherwise 300 GB has to be processed twice.

Effort: **S** is up to a day, **M** is 2–5 days, **L** is 1–3 weeks. Status: **done**, **in progress**,
**planned**.

Every retrieval or generation change follows the `armchat-retrieval-change` skill. Baselines:

| Check | Command | Baseline (refresh after each change) |
|---|---|---|
| Retrieval recall (no LLM) | `./scripts/eval-qa.sh kit --mode retrieval` | scenarios hybrid evidence R@10 **0.833**, all evidence in prompt **0.825**; tune_lookup hybrid evidence R@10 **0.861** |
| Answer quality | `EVAL_LOCAL_GENERATOR=1 ./scripts/eval-qa.sh kit --mode e2e --language hy` | last official headline: scenarios **0.869** / 0 critical; `fresh_client` **0.672** / **9** critical (2027-01-01, before later search fixes) |
| Chunk embedding fit | `dbq.sh sql` on `chunks.token_count` | max ≤ 512 (2027-01-02 max **501**) |
| Container memory | `docker stats --no-stream` | Qdrant **877 MiB / 1 GiB** on 2027-01-02; PostgreSQL 218 MiB / 1 GiB |

The test corpus is too small to show later break points, so item **1.2** (scale benchmark) remains
required. Items marked "at 1M points" are verified with it.

## What to do next (priority after the 2027-01-02 review)

Quality work on the current FSM corpus comes before 300 GB import work. Scaling items stay required
before the corpus grows.

| Priority | Item | Expected benefit |
|---|---|---|
| **P0** | Remeasure headline `scenarios` + `fresh_client` on the live stack | Current scores predate the 2027-01-02 search fixes |
| **P0** | Fix held-out client retrieval and the 9 critical errors | `fresh_client` 0.672 is the quality gap; credit, mortgage, deposits, records |
| **P0** | Qdrant memory: drop stale collections, then **2.1** / raise the 1 GiB limit | Container is already at 86% with 10.5k points |
| **P1** | Refresh outdated legal sources, starting with the ԱՊՊԱ law | Stored PDF is behind ARLIS 2026 amendments |
| **P1** | Re-review OCR pages still flagged on published 8/05 and 8/07 | 8 review pages remain on published versions |
| **P1** | **1.2** Scale benchmark | Prove latency/recall at 100k–5M points; replace linear guesses |
| **P1** | **2.1** INT8 Qdrant quantization + originals on disk | Removes the next memory break before ~2.5 GB of PDFs |
| **P1** | **2.2** `compose.large.yaml` memory budgets | Room for Qdrant/PostgreSQL once quantized |
| **P2** | **3.0 → 3.1 → 3.3** Sample profile, GPU embedding, N workers | Import time: years → weeks |
| **P2** | **Quality: reranker** after headline remeasure | Better context for the generator; fewer wasted prompt tokens |
| **P2** | **2.3** Store chunk text once | ~35% less PostgreSQL chunk storage |
| **Skip** | pgvector-only migration | Wrong tradeoff at 16.5M+ chunks |

## Phase 0: done

These changes are already deployed and measured.

| Change | Where | Effect |
|---|---|---|
| Trigram branch of keyword search off by default | `LEXICAL_TRIGRAM_ENABLED=false` | Avoided multi-second `pg_trgm` scans |
| Weighted rank fusion, keyword weight 0.3, later **1.0** | `RRF_LEXICAL_WEIGHT` | Better hybrid ranking; live default is now 1.0 |
| Generator `qwen/qwen3.5-35b-a3b` (OpenRouter), later local `qwen3.6:27b` | `compose.openrouter.yaml`, Mac Ollama | Full-set accuracy 0.527 → 0.621 on the old corpus; live chat is now `qwen3.6:27b` |
| OpenRouter providers pinned + `data_collection: deny` | `LLM_OPENAI_EXTRA_BODY` | Lower p95; privacy routing |
| 8 parallel answers in OpenRouter mode | `OPENROUTER_MAX_CONCURRENCY` | ~3.1× throughput |
| Ingest worker on demand | `--autoscale=1,0` | Idle ~70 MB |
| Retention and quick/deep reconciliation | `JOB_RETENTION_*`, deep payload | Tables no longer grow forever |
| **Keyword ranking in Qdrant (was 1.1)** | `LEXICAL_PROVIDER=qdrant`, `application/sparse.py`, `adapters/qdrant_lexical.py` | Keyword p50 68 ms → **6 ms**; hybrid R@10 **0.803**; PG keeps exact refs |
| **ATE-2 chunk budget verified** | `application/chunking.py`, live `token_count` | No chunk exceeds 512 embedding tokens |
| Optional Adminer on loopback | `compose.debug.yaml` | Local DB browser at `127.0.0.1:8081` |
| Local Ayb path documented (MLX / vLLM) | `docs/operations.md`, `compose.ayb-mlx.yaml` | Ayb needs **its** tokenizer (`Metric-AI/Ayb-0.5-9B`), not stock Qwen; Ollama import garbles Armenian |

Worker leases and fencing that make several ingest workers safe were already in place.

## Phase 1: keyword search (before ~0.5 GB of PDFs)

### 1.1 Move keyword ranking into Qdrant (**done** 2026-12-07)

Shipped as a dedicated sparse collection (fingerprint-named), BM25-style encoder with Armenian
stopwords and prefix tokens, PostgreSQL exact-reference branch fused at double weight, setting
`LEXICAL_PROVIDER=postgres|qdrant` (default **qdrant**), `rebuild-lexical`, readiness gate
`lexical_index`. Measured: hybrid R@10 0.786 → **0.803**, keyword p50 **6 ms**. See
[docs/improvements.md](docs/improvements.md) section 0 (row E) and [docs/operations.md](docs/operations.md)
(keyword index runbook).

Open follow-ups (not blockers): cap very common reference `ILIKE` scans; drop PG FTS/`tsv` once the
`postgres` provider is retired; optional Armenian stemmer (keyword-only Armenian recall remains weak;
dense carries most hy questions).

### 1.2 Build a scale benchmark (**planned** — next P0)

- **What:** load synthetic chunks into PostgreSQL and Qdrant at 100k, 1M and 5M points (noise in the same
  KB vs other workspaces). Run the existing question set against the real documents inside that soup.
- **Why:** every later exit criterion is still a linear extrapolation from 2.8k chunks.
- **Touches:** `evaluation/`, `scripts/eval-qa.sh`; separate workspace/DB only.
- **Effort:** M.
- **Exit:** reproduces today's latency at 2.8k points; reports p50/p95 per step and R@10 at each size.

### 1.3 Bound the PostgreSQL keyword query (**planned**, stopgap)

- **What:** AND semantics + candidate cap in `PostgresLexicalIndex` for the `postgres` fallback; also
  consider capping very common exact-reference `ILIKE` patterns under the `qdrant` provider.
- **Effort:** S.
- **Exit:** fallback keyword p95 &lt; 200 ms at 1M points in 1.2; no timeout under load.

### 1.4 Run dense and keyword retrieval in parallel (**planned**)

- **What:** run dense and lexical branches concurrently in `haystack_rag.py`.
- **Why:** saves ~min(embed, keyword) ≈ 0.2 s today.
- **Effort:** S–M.
- **Exit:** identical sweep; answer p50 ≥ 0.1 s lower.

## Phase 2: Qdrant and PostgreSQL sizing (before ~2.5 GB of PDFs, ~140k points)

Do **before** bulk import. These change what is stored or how collections are laid out.

### 2.1 Quantize vectors and move originals to disk (**planned** — P0)

- **What:** int8 scalar quantization (`always_ram`), originals + HNSW `on_disk`, search with rescoring /
  oversampling 2. Setting `none|int8|binary`. Migrate via rebuild / new collection.
- **Why:** float32 RAM ~80 GB at 16.5M points; int8 path ~20 GB RAM + ~70 GB disk.
- **Touches:** `adapters/qdrant_index.py`, settings, wiring, `.env.example`.
- **Effort:** M.
- **Exit:** dense R@10 drop ≤ 0.01; dense p95 ≤ 30 ms at 5M points (1.2); RAM per point ≤ ~1.3 KB.

### 2.2 Large-deployment Compose override (**planned** — P0)

- **What:** `compose.large.yaml`: Qdrant ~24 GB, PostgreSQL ~16 GB (`shared_buffers` ≈ 4 GB, etc.).
- **Effort:** S.
- **Exit:** healthy stack; no OOM during 5M-point benchmark.

### 2.3 Store chunk text once (**planned** — P1)

- **What:** stop storing three full text copies per chunk (raw / retrieval / lexical). Prefer deriving
  retrieval (and, once FTS is retired, lexical) at index time from a single stored form. Keep the trigram
  index while exact references need it.
- **Why:** ~35% of chunk storage (~40 GB of the ~120 GB PostgreSQL projection). Main bloat today is
  **three representations per chunk**, not only page↔chunk overlap.
- **Touches:** migration, `tables.py`, `ChunkRepo`, `chunking.py`, rebuild CLI.
- **Effort:** M.
- **Exit:** derived retrieval text byte-identical for current chunks (vectors unchanged); ≤ 4.2 KB/chunk
  in PostgreSQL (from ~6.4 KB).

### 2.3b Offset-based page/chunk storage (**planned**, optional P2)

- **What:** store immutable page text once; chunks keep `start_offset` / `end_offset` (character offsets on
  NFC-normalized text); multi-page chunks via a `chunk_spans` table. Load text with `substring` after
  Qdrant returns ids.
- **Why:** further dedup when overlap between chunks and page text still hurts after 2.3.
- **Trade-off:** more CPU and possible TOAST decompression on every chat load; must beat stored
  `retrieval_text` on latency before adopting.
- **Effort:** L.
- **Exit:** storage win with chat text-load p95 not worse than today on the scale benchmark.

### 2.4 Reconciliation proportional to change (**planned**)

- **What:** Qdrant facet counts on `document_version_id` instead of scrolling every point in deep reconcile.
- **Effort:** S–M.
- **Exit:** deep run &lt; 5 minutes at 5M points; same orphans as scroll on a seeded test.

## Phase 3: ingestion throughput (before the bulk import of 300 GB)

### 3.0 Profile a representative 1 GB sample (**planned** — first in this phase)

Replace import-time assumptions with measured s/page by route (native / OCR / tables) and duplicate rates.

### 3.1 GPU embedding service (**planned** — P1)

CUDA embedding image, batch 64; device not in fingerprint (vectors stay valid). Exit: ≥ 300 passages/s;
cosine ≥ 0.999 vs CPU on a fixed set; sweep unchanged.

### 3.2 Fast extraction for born-digital pages (**planned**)

pdfium fast path; Docling/TableFormer FAST for hard pages. Changes processing profile → **before** bulk
import.

### 3.3 Several ingest workers (**planned**)

`docker compose up -d --scale worker=N` with `--autoscale=1,0`. Leases already safe.

### 3.4 Near-duplicate removal (**planned**)

Checksum exists; add MinHash / shingles. Cuts import time and “contradiction” answers across copies.

### 3.5 Bulk-load mode and resumable rebuilds (**planned**)

Deferred HNSW during bulk upsert; resumable `rebuild-vectors` / `rebuild-lexical` / profile switch.

Import one knowledge base at a time so each can be published and evaluated before the next.

## Phase 4: large-scale operations and multiple nodes

- **4.1** Backups at size (`pg_basebackup` + WAL, Qdrant snapshots, restic for blobs).
- **4.2** Metrics (PG, Qdrant, API step latency) on the internal network only.
- **4.3** Scale out API workers (+ embedding replica if no GPU).
- **4.4** Partition `chunks` by workspace (only with many tenants).
- **4.5** Qdrant multi-node or binary quantization (only at ~60M vectors).

## Quality track (alongside Phases 2–4)

Hybrid retrieval is done. Remaining quality work as the corpus grows:

- **Reranker on GPU (planned, M — P1).** `bge-reranker-v2-m3` is implemented but **off**. Enable for top
  ~30 on GPU; measure Armenian held-out accuracy and R@5; target rerank ≤ 300 ms. Then experiment with
  tighter evidence budgets (e.g. 2–4k generator tokens) **after** rerank, not instead of retrieval.
- **Metadata filters (planned).** Document type, period, language as Qdrant payload indexes, always
  intersected with `AuthorizedScope`.
- **Collapse near-duplicates in results (planned).** Uses signatures from 3.4.
- **Per-KB eval sets (planned).** Regenerate Q&A per knowledge base; keep hand-written exact-reference
  items.
- **User feedback loop (planned, later).** Thumbs up/down are already stored (`feedback` table) but **not**
  applied to ranking. First: mine downvotes into eval; then optional doc boosts; only later any training.

## Target hardware and import time

Single node for 300 GB of PDFs ([docs/scaling.md](docs/scaling.md)):

| Resource | Size | Main consumers |
|---|---|---|
| CPU | 16–32 vCPU | ingest workers, PostgreSQL, API |
| RAM | 64 GB min planning, 128 GB preferred | Qdrant ~24–64 GB after quant, PostgreSQL ~16–32 GB |
| GPU | one 24 GB card (e.g. L4) | embeddings, reranker, Docling |
| Disk | 1–2 TB NVMe | blobs 300 GB, artifacts ~30 GB, Qdrant ~90 GB, PostgreSQL ~120 GB, backups |

Generator may stay on OpenRouter or run locally (Ayb via vLLM on NVIDIA / MLX on Mac). Prompt cost scales
with questions, not corpus size.

### Rough import time for 300 GB

| Setup | Total wall clock (order of magnitude) |
|---|---|
| Today: one CPU worker | ~10 months to ~2.4 years |
| GPU embedding, 6 workers, fast path | **~1–5 weeks** |

Assumptions and sensitivity: see [docs/scaling.md](docs/scaling.md). Item **3.0** replaces guesses with
measurements from a real 1 GB sample **before** buying hardware or starting the bulk import.

## Risks and open decisions

- **Keyword engine.** Qdrant sparse is the default. OpenSearch remains the documented alternative if
  stemming / analyzer quality ever beats sparse+refs at 1M points in 1.2.
- **Same vs dedicated sparse collection.** Dedicated (current) survives embedding-model changes; one
  collection would allow a single Query API fusion. Revisit only if the second request shows in latency.
- **Cross-tenant IDF.** Sparse IDF is collection-wide; record/limit before a second real tenant
  ([docs/security.md](docs/security.md)).
- **Quantization recall.** int8 usually fine; binary on this Armenian embedding is unproven — require
  sweep + oversampling.
- **Unknown document mix.** Import time can vary ~10× with scanned/chart-heavy share → do **3.0** first.
- **Ingesting twice.** **2.1, 2.3, 3.2** change stored layout. Freeze them before bulk import.
- **Answer quality at size.** Accuracy on 149 docs may drop with many near-duplicates → quality track.
- **Generator.** Live chat and tests use local `qwen3.6:27b`. Do not switch back to Ayb. Ayb needs its
  extended tokenizer for prompt budgets; embeddings stay on ATE-2. License CC BY-NC for Ayb.
- **Headline scores are stale.** The 2027-01-01 scenario / `fresh_client` e2e runs predate list-item
  pins and the ԱՊՊԱ wording fix. Remeasure before treating 0.869 / 0.672 as current.
- **Cost / egress.** GPU host is the main new cost; OpenRouter still receives excerpts in hosted mode.

## External architecture review → roadmap map (2026-12-16)

Mapping of the improvement list discussed in chat to this file:

| External item | Roadmap disposition |
|---|---|
| 1. Avoid duplicate text / offsets | **2.3** (store once) then optional **2.3b** (offsets) |
| 2. Check 512-token embedding chunks | **Done / monitor** — Phase 0 verified; re-check after chunking changes |
| 3. Qdrant INT8 quantization | **2.1** (P0) |
| 4. Filter permissions before search | **Already implemented** — keep as invariant; optional richer metadata = quality track |
| 5. Reranker | **Quality track (P1)** |
| 6. Qdrant rebuildable + fingerprints | **Mostly done**; harden in **3.5** |
| 7. Deterministic ids / idempotent upsert | **Already done** in ingest |
| 8. pgvector-only | **Rejected** for 300 GB target; keep Qdrant |
| 9. Final hybrid architecture sketch | Aligns with current + this roadmap (PG text/ACL, Qdrant hybrid, GPU embed/rerank) |
| 10. Priority table | Superseded by **What to do next** above |
