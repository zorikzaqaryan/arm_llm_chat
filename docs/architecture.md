# Architecture

More diagrams (deployment, sequences, job state machine, data model, evaluation harness):
[architecture-diagrams.md](architecture-diagrams.md).

## Components

```mermaid
flowchart TD
    U["Streamlit UI (ui)"] -->|bearer token, NDJSON stream| A["FastAPI + access policy (api)"]
    A --> P["PostgreSQL: canonical state + exact-reference search"]
    A --> R["RagEngine (Haystack pipelines, in-process)"]
    R --> E["Embedding service (ATE-2-large)"]
    R --> Q["Qdrant (scoped dense + sparse keyword search)"]
    R --> P
    R --> L["Ollama: qwen3.6:27b (Mac native) / armenian-chat-v1 in default Compose"]
    P --> D["Outbox dispatcher"]
    D --> B["Redis / Celery"]
    B --> W["Ingest worker: Docling + Tesseract hye"]
    B --> M["Maintenance worker: cleanup, purge, reconcile"]
    W --> F["Private blob volume"]
    W --> P
    W --> E
    W --> Q
```

Only the UI port is published (127.0.0.1). Runtime services share the `backend` network, which is
`internal: true` (no outbound internet). In the default Compose mode, Ollama additionally joins `egress`
so `model-init` can pull the pinned model; see [security.md](security.md) to remove it after
provisioning. The current Mac stack uses native host Ollama `qwen3.6:27b` through
`compose.mac-external.yaml`.

## Layering and replaceability

`packages/domain` defines immutable records (`Principal`, `AuthorizedScope`, `Chunk*`, `SearchHit`,
`Passage`, `Evidence`, `Answer`, ...) and `Protocol` ports. `packages/application` implements use
cases against those ports only. Vendor SDKs are imported only in `packages/adapters` and `apps/*`;
`tests/unit/test_import_boundaries.py` enforces this with an AST scan.

| Port | Implementation | Replace by |
|---|---|---|
| `RagEngine` | `adapters/haystack_rag.py` (Haystack 3.5 pipelines around `application/rag.py`) | plain Python pipeline |
| `ChatModel` | `OllamaChatModel` (native `/api/chat`, JSON schema, `think:false`, `num_ctx`); `OpenAICompatibleChatModel` | vLLM / Transformers server |
| `TokenCounter` | `HFChatTemplateCounter` (pinned Qwen3.5 tokenizer + chat template, thinking disabled) | provider counter |
| `EmbeddingClient` | `HttpEmbeddingClient` → `apps/embedding` | other model service (new profile) |
| `VectorIndex` | `QdrantVectorIndex` | pgvector |
| `LexicalIndex` | `ReferenceAndSparseIndex` (default, `LEXICAL_PROVIDER=qdrant`): `QdrantLexicalIndex` BM25 sparse vectors (`application/sparse.py`) + `PostgresLexicalIndex` exact references only. `PostgresLexicalIndex` alone (`postgres`): `simple` FTS + prefix terms, exact-reference ILIKE, optional pg_trgm | OpenSearch Armenian analyzer |
| `LexicalStore` | `QdrantLexicalIndex` (writes, kept in sync by `JobRunner`; rebuilt by `api.cli rebuild-lexical`) | same as above |
| `Reranker` | `NoopReranker` (default), `HttpReranker` → `apps/reranker` | other cross-encoder |
| `Extractor` | `RoutingExtractor` → `PdfExtractor` (Docling/pdfium + Tesseract) / `DocxExtractor` | remote parser |
| `Chunker` | `ArmenianChunker` | other policy (new processing revision) |
| `BlobStore` | `FilesystemBlobStore` | S3-compatible store |
| `JobQueue` | `CeleryJobQueue` | other durable queue |
| `AuthorizationService` | `PolicyAuthorizationService` | external policy engine |
| `IdentityProvider` | `LocalSessionAuth` (opaque sessions) | OIDC |

## Request flow (chat)

1. Bearer token → session digest lookup → user active → membership → `Principal` (every request).
2. `resolve_scope`: workspace revision is read first, then readable KBs (manager: all active KBs of
   own workspace; client: explicit grants). Requested KB/document IDs outside the set → 404.
3. Question length and embedding-token checks (422 on overflow, no truncation).
4. Idempotent run creation keyed by `(conversation, owner, idempotency_key)`; a replay never calls
   the model again.
5. Deployment-wide generation slot (Redis semaphore with expiring leases + per-user cap).
6. Retrieval pipeline: query embedding → Qdrant search with filter built from `AuthorizedScope`
   inside the adapter → keyword search with the same scope (Qdrant sparse + PostgreSQL exact references) →
   RRF `1/(60+rank)` →
   **PostgreSQL re-check of every candidate** (ACL, active published version, processing revision,
   tombstones) before any text is loaded → optional rerank → selection with per-document cap →
   same-section neighbour expansion. Underfilled results retry with 80 then 160 candidates; never
   without filters. A pasted clause is also searched and pinned, and a numbered decision is not
   treated as a precedent. Everyday wording is also searched in the law's terms, and a law named
   by a short name such as ԱՊՊԱ is searched in that document first.
7. Generation pipeline: exact token budget with the generator's own template
   (`context − output − safety`), evidence reduced at block boundaries if needed, JSON-schema output
   whose `source_ids` enum is the supplied markers, Pydantic validation and allowlist, one repair,
   then safe abstention.
8. Final release in one transaction: scope re-resolved, every cited document still readable and its
   version still current, otherwise the answer is discarded (`scope_changed`). Only then is the
   answer persisted and streamed (progress events before, one validated answer after).

## Ingestion flow

Upload streams to a staging file inside the blob volume while hashing; type, encryption, macro and
zip-bomb checks run on the staged bytes; the blob is committed by atomic rename to a server-chosen
content-addressed key; document/version/job/outbox rows are created in one transaction. The
dispatcher publishes outbox events to Celery (at-least-once). Workers claim jobs with leases and
fencing tokens, persist progress per stage, and publish by atomically switching
`documents.current_version_id` after verifying chunk, vector and keyword-index counts. Reconciliation recovers
expired leases, re-queues messages Redis may have lost, fails stale chat runs, removes orphan
vectors, keyword points and blobs, and purges expired tombstones.

PDF pages are routed individually: pdfium inspects the text layer (density, replacement
characters, legacy-font mojibake, character plausibility, ink coverage); usable pages go through
Docling (layout, headings, tables; OCR off) with a pdfium fallback, unusable pages through
Tesseract `hye` at 300 DPI (pixel-capped). Scanned pages also run Docling table extraction so
rating grids keep their cells. A first-page running header is kept when it carries a document
title. Headings stay in chunk source text. One route per page, merged in page order. Low OCR
confidence marks the version `needs_review`; nothing is published until a manager acknowledges.

## Decisions and deviations from the specification

| Topic | Decision | Reason |
|---|---|---|
| CLI module name | `python -m api.cli` instead of `python -m app.cli` | Package names follow the required `apps/api` layout. |
| Maintenance queue | Separate `worker-maintenance` service (backend image) | Per-queue concurrency; OCR concurrency 1 does not block cleanup. |
| Staging location | Upload staging inside the blob volume (`/data/blobs/.staging`) | Atomic rename requires one filesystem (found by the real run). |
| torch/torchvision | Both from the PyTorch CPU index on Linux | Mixed indexes broke `torchvision::nms` (Docling layout model). |
| Docling headings | Chapter/article levels re-derived from Armenian legal patterns; list markers restored | Docling returned flat heading levels and dropped clause numbers. |
| Encrypted PDFs | Password-protected PDFs rejected; owner-restriction-only PDFs accepted | They open without a password and remain extractable. |
| Query rewriting | Implemented, disabled by default (`RAG_QUERY_REWRITE_ENABLED`) | Extra CPU inference; P1 in the spec. |
| Reranker | Implemented, disabled | Enable only after evaluation shows benefit. |
| Metrics | JSON logs + `api.cli metrics` aggregate (no exporter) | No mandatory hosted tracing; exporter interface left for later. |
| Superseded versions | Vectors removed; chunk rows kept for historic citations | History shows "previous version" sources; retrieval never sees them. |
| Keyword search | Qdrant sparse BM25 (own tokenizer, prefix tokens for inflection) in a dedicated collection named by the encoder fingerprint, plus PostgreSQL exact-reference `ILIKE`; FTS kept as `LEXICAL_PROVIDER=postgres` | FTS cost grew with the corpus (~71% of chunks matched per question). Measured: hybrid R@10 0.786 → 0.803, keyword p50 68 → 6 ms. A separate collection is rebuilt from PostgreSQL text without re-embedding ([improvements.md](improvements.md), 0 E). |

## Primary references

Sources consulted for the specification (2026-12-02). Model runtime licensing (Ollama, MIT) and
model-weight licensing (Qwen3.5: Apache-2.0; ATE-2: MIT; Ayb: CC BY-NC 4.0) are separate; the
selected weights' licenses are recorded in `config/generated/model-manifest.json`.

- **S01 — Ollama Docker:** CPU/GPU deployment examples. [Official source](https://docs.ollama.com/docker)
- **S02 — Ollama OpenAI compatibility:** supported API subset, local access behavior, and context configuration. [Official source](https://docs.ollama.com/api/openai-compatibility)
- **S03 — Docker Compose GPU access:** host prerequisites and GPU device reservations. [Official source](https://docs.docker.com/compose/how-tos/gpu-support/)
- **S04 — Haystack custom components:** explicit component interfaces and pipeline integration. [Official source](https://docs.haystack.deepset.ai/docs/custom-components)
- **S05 — Ollama FAQ:** local operation, disabling cloud features, and Docker/macOS GPU limitation. [Official source](https://docs.ollama.com/faq)
- **S06 — Qwen3.5 Ollama catalog:** actual model tags. [Official source](https://ollama.com/library/qwen3.5)
- **S07 — Ollama structured outputs:** local schema-constrained generation. [Official source](https://docs.ollama.com/capabilities/structured-outputs)
- **S08 — Ayb-0.5-9B model card:** model identity, tokenizer adaptation, license, and context-testing caveat. [Official source](https://huggingface.co/Metric-AI/Ayb-0.5-9B)
- **S09 — Ollama model import:** import workflow; support must still be verified. [Official source](https://docs.ollama.com/import)
- **S10 — ATE-2-large model card:** dimensions, sequence limit, prefixes, pooling, normalization, and license. [Official source](https://huggingface.co/Metric-AI/armenian-text-embeddings-2-large)
- **S11 — Qdrant multitenancy:** tenant/payload-scoped search design. [Official source](https://qdrant.tech/documentation/manage-data/multitenancy/)
- **S12 — PostgreSQL pg_trgm:** trigram matching and indexes. [Official source](https://www.postgresql.org/docs/current/pgtrgm.html)
- **S13 — Docling:** supported formats and OCR engines. [Official source](https://docling-project.github.io/docling/usage/supported_formats/) and [Official source](https://docling-project.github.io/docling/concepts/OCR/)
- **S14 — Tesseract language data:** Armenian `hye` support. [Official source](https://tesseract-ocr.github.io/tessdoc/Data-Files-in-different-versions.html)
- **S15 — Unicode Armenian script:** punctuation and ligatures. [Official source](https://www.unicode.org/versions/Unicode16.0.0/core-spec/chapter-7/)
- **S16 — Celery tasks:** idempotency, acknowledgments, and worker-loss semantics. [Official source](https://docs.celeryq.dev/en/stable/userguide/tasks.html)
- **S17 — Multilingual reranker candidate:** [Official source](https://huggingface.co/BAAI/bge-reranker-v2-m3)
- **S18 — Streamlit chat elements:** chat messages, input, and progress. [Official source](https://docs.streamlit.io/develop/api-reference/chat)
- **S19 — OpenSearch Armenian analyzer:** Armenian lexical processing. [Official source](https://docs.opensearch.org/latest/analyzers/language-analyzers/armenian/)
- **S20 — Qwen3.5 model/license reference:** [Official source](https://huggingface.co/Qwen/Qwen3.5-9B)
- **S21 — Creative Commons BY-NC 4.0:** noncommercial license terms. [Official source](https://creativecommons.org/licenses/by-nc/4.0/)
