# Architecture diagrams

Companion to [architecture.md](architecture.md) (decisions and invariants). These diagrams describe the
code as of 2026-12-06. The current Mac stack uses native Ollama `qwen3.6:27b` (`./scripts/up-mac.sh`);
OpenRouter remains an optional hosted mode. Latencies quoted in later sections include older OpenRouter
runs; live 2027-01-02 chat is dominated by local 27B generation (~84 s p50), not by search.

**Downloadable PNG/SVG flows** (ingest + hybrid chat): [diagrams/](diagrams/).

1. [System context](#1-system-context)
2. [Containers, networks and volumes](#2-containers-networks-and-volumes)
3. [Code layering (hexagonal)](#3-code-layering-hexagonal)
4. [Chat request: sequence and measured latency](#4-chat-request-sequence-and-measured-latency)
5. [Retrieval and generation pipeline](#5-retrieval-and-generation-pipeline)
6. [Document ingestion: upload to publication](#6-document-ingestion-upload-to-publication)
7. [Job lifecycle (state machine)](#7-job-lifecycle-state-machine)
8. [Data model](#8-data-model)
9. [Q&A accuracy harness](#9-qa-accuracy-harness)
10. [On-demand ingest worker](#10-on-demand-ingest-worker)
11. [Reconciliation: quick and deep](#11-reconciliation-quick-and-deep)

## 1. System context

```mermaid
flowchart LR
    manager(["Manager<br/>uploads, reviews OCR, grants access"])
    client(["Client<br/>asks questions"])
    subgraph host["Single host (Docker Compose)"]
        app["Armenian Document Chat<br/>UI + API + workers + stores"]
    end
    openrouter[("OpenRouter<br/>optional hosted generator")]
    ollama[("Local Ollama<br/>qwen3.6:27b on the current Mac stack")]
    hf[("Hugging Face / Ollama registry<br/>model download, setup only")]

    manager -- "browser, 127.0.0.1:8501" --> app
    client -- "browser, 127.0.0.1:8501" --> app
    app -- "prompt + retrieved excerpts (OpenRouter mode only)" --> openrouter
    app -. "default mode, no egress" .-> ollama
    app -. "model-init only" .-> hf
```

In OpenRouter mode, the question and the retrieved document excerpts leave the host. Embeddings, search,
documents and chat history stay local.

## 2. Containers, networks and volumes

```mermaid
flowchart TB
    browser(["Browser"])

    subgraph frontend["network: frontend"]
        ui["ui<br/>Streamlit :8501<br/>768 MB"]
    end

    subgraph backend["network: backend (internal, no internet)"]
        api["api<br/>FastAPI + RagEngine (Haystack)<br/>1.5 GB"]
        emb["embedding<br/>ATE-2-large, 1024-d<br/>3 GB, 4 CPU"]
        pg[("postgres 17<br/>canonical state + exact-reference search<br/>1 GB")]
        qd[("qdrant 1.20<br/>dense vectors + sparse keyword index, rebuildable<br/>1 GB")]
        rd[("redis 8<br/>Celery broker, limits<br/>256 MB")]
        disp["dispatcher<br/>outbox to Celery, schedules reconcile<br/>256 MB"]
        wi["worker (ingest queue, autoscale 1,0)<br/>Docling + Tesseract hye/eng<br/>idle 70 MB, busy up to 6 GB"]
        wm["worker-maintenance<br/>cleanup, purge, reconcile (quick / deep)<br/>512 MB"]
    end

    subgraph egress["network: egress"]
        or[("OpenRouter API")]
    end

    browser -- "127.0.0.1 only" --> ui
    ui -- "HTTP + NDJSON stream" --> api
    api --> pg & qd & rd & emb
    api -- "OpenRouter mode" --> or
    disp --> pg
    disp -- "publish job ids" --> rd
    rd --> wi & wm
    wi --> pg & qd & emb
    wm --> pg & qd

    blobs[["volume: blobs<br/>originals + extraction artifacts"]]
    models[["volume: models<br/>HF cache, read-only at runtime"]]
    api --- blobs
    wi --- blobs
    wm --- blobs
    emb --- models
    wi --- models
    api --- models
```

Only `ui` publishes a port. `ollama` (not shown) is disabled in OpenRouter mode. `reranker` exists behind
the `reranker` profile and is off by default.

## 3. Code layering (hexagonal)

```mermaid
flowchart LR
    subgraph apps["apps/* (entrypoints)"]
        a_api["api: routes, CLI"]
        a_worker["worker: celery_app, dispatcher, model_init"]
        a_ui["ui: Streamlit"]
        a_emb["embedding / reranker services"]
    end
    subgraph adapters["packages/adapters (vendor SDKs live only here)"]
        wiring["wiring.Container (lazy DI)"]
        ad["db/*, qdrant_index, llm, haystack_rag,<br/>extract_pdf/docx, embedding_http, celery_queue, redis_limits"]
    end
    subgraph core["core (no vendor imports, enforced by test_import_boundaries)"]
        appl["application: chat, rag, jobs, documents,<br/>chunking, authorization, auth, admin"]
        dom["domain: models, records, ports (Protocols), errors, text"]
        con["contracts: v1 Pydantic API schemas"]
    end
    apps --> wiring --> ad
    ad -- "implements ports" --> dom
    appl --> dom
    a_api --> con
    wiring --> appl
```

## 4. Chat request: sequence and measured latency

Older OpenRouter measurement (`chat_runs.details.timings`): total 5.1 s, of which the LLM call is 4.6 s (90%).
On 2027-01-02 with local `qwen3.6:27b`, LLM generate p50 is ~84 s and retrieval stays in tens of milliseconds.

```mermaid
sequenceDiagram
    autonumber
    participant UI as ui (Streamlit)
    participant API as api (ChatService)
    participant PG as PostgreSQL
    participant RL as Redis (semaphore)
    participant EMB as embedding
    participant QD as Qdrant
    participant LLM as OpenRouter

    UI->>API: POST /conversations/{id}/messages (question, idempotency key)
    API->>PG: session, membership, resolve_scope (ACL)
    API->>EMB: /v1/tokenize (question length check)
    API->>PG: create chat_run + user message (idempotent)
    API-->>UI: accepted (NDJSON)
    API->>RL: acquire generation slot (deployment + per user)
    API->>EMB: embed query (~200 ms)
    API->>QD: dense search, filter from AuthorizedScope (~5 ms)
    API->>QD: keyword search: sparse BM25, same filter (~3 ms)
    API->>PG: exact references (ILIKE, ~3 ms; FTS was 68-85 ms, trigram 2.4 s)
    API->>PG: re-check ACL / active version for every candidate (~3 ms)
    API->>PG: neighbour expansion for short hits
    Note over API: pack evidence with the Qwen tokenizer (~40 ms, ~8k prompt tokens)
    API->>LLM: chat/completions, JSON schema with S1..Sn enum (~4.6 s)
    LLM-->>API: JSON answer
    Note over API: validate (Pydantic + source allowlist), one repair at most
    API->>PG: final release: re-resolve scope, versions current, persist answer + sources
    API-->>UI: answer event (paragraphs + citations)
    API->>RL: release slot
```

## 5. Retrieval and generation pipeline

```mermaid
flowchart LR
    q["question<br/>(+ rewritten query if enabled)"] --> qe["QueryEmbedder"]
    qe --> dense["DenseRetriever<br/>Qdrant top 40"]
    q --> lex["LexicalRetriever<br/>Qdrant sparse + PostgreSQL refs, top 40"]
    dense --> fuse["RankFuser<br/>weighted RRF: dense 1.0, lexical 0.3"]
    lex --> fuse
    fuse --> acl["AuthorizedPassageLoader<br/>PostgreSQL ACL re-check, near-dup drop"]
    acl --> rr["RerankStep<br/>(Noop by default)"]
    rr --> sel["EvidenceSelector<br/>6 target, 8 max, per-doc cap"]
    sel --> exp["ContextExpander<br/>same-section neighbours"]
    exp -- "underfilled: retry with 80, then 160" --> dense
    exp --> pack["EvidencePacker<br/>exact token budget"]
    pack --> gen["StructuredGenerator<br/>JSON schema"]
    gen --> val["AnswerValidator<br/>allowlist, 1 repair, else abstain"]
    val --> ans["Answer + cited Evidence"]
```

## 6. Document ingestion: upload to publication

Measured: 156 ingest jobs, median ~24 s per job, total worker busy time 5.4 h. The two image-heavy annual
reports took about 1.75 h each (~50 s/page).

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager (UI / bulk-ingest CLI)
    participant API as api (DocumentService)
    participant BL as blob volume
    participant PG as PostgreSQL
    participant D as dispatcher
    participant R as Redis
    participant W as worker (ingest)
    participant EMB as embedding
    participant QD as Qdrant

    M->>API: upload PDF/DOCX
    API->>BL: stream to staging, sha256, type/zip-bomb/macro checks
    API->>BL: atomic rename to content-addressed key
    API->>PG: document + version + job + outbox row (one transaction)
    loop every 2 s
        D->>PG: claim pending outbox events
        D->>R: send_task(job_id) on queue "ingest"
        D->>PG: mark published, job queued
    end
    R->>W: deliver job_id (acks_late)
    W->>PG: claim lease (fencing token)
    W->>BL: read original
    Note over W: pdfium probe per page -> Docling (native) / Tesseract (OCR)
    W->>BL: extraction artifact (resume point)
    W->>PG: pages (needs_review stops here until a manager acknowledges)
    Note over W: ArmenianChunker (360 tokens, 48 overlap)
    W->>PG: chunks (deterministic ids)
    loop batches of 16
        W->>EMB: embed passages
        W->>QD: upsert points
        W->>PG: chunk_embeddings indexed
    end
    W->>QD: count points == chunk count
    W->>PG: lock document, switch current_version_id, finish job, outbox cleanup of old version
```

## 7. Job lifecycle (state machine)

```mermaid
stateDiagram-v2
    [*] --> pending: created with outbox row
    pending --> queued: dispatcher published
    queued --> running: worker claimed lease
    queued --> queued: reconcile re-publishes after 15 min (idempotent)
    running --> succeeded
    running --> needs_review: low OCR confidence
    running --> pending: transient error, backoff with jitter
    running --> pending: lease expired (worker died), reconcile recovers
    running --> failed: permanent error or attempts exhausted
    pending --> cancelled: cancel requested
    queued --> cancelled
    running --> cancelled: checked between stages and batches
    needs_review --> pending: manager acknowledges or re-runs OCR
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
```

## 8. Data model

Core tables (PostgreSQL is authoritative; Qdrant holds one point per `chunk_embeddings` row).

```mermaid
erDiagram
    workspaces ||--o{ workspace_memberships : has
    users ||--o{ workspace_memberships : "member of"
    workspace_memberships ||--o{ auth_sessions : opens
    workspaces ||--o{ knowledge_bases : owns
    knowledge_bases ||--o{ kb_grants : "read grants"
    workspace_memberships ||--o{ kb_grants : receives
    knowledge_bases ||--o{ documents : contains
    documents ||--o{ document_versions : "versions (current_version_id)"
    document_versions ||--o{ document_pages : "per-page text, method, quality"
    document_versions ||--o{ chunks : "split into"
    chunks ||--o{ chunk_embeddings : "indexed as"
    embedding_profiles ||--o{ chunk_embeddings : "model fingerprint"
    workspaces }o--|| embedding_profiles : "active profile"
    document_versions ||--o{ jobs : "ingest / cleanup"
    jobs ||--o{ outbox_events : "delivery attempts"
    workspace_memberships ||--o{ conversations : owns
    conversations ||--o{ chat_runs : "idempotent runs"
    conversations ||--o{ messages : contains
    chat_runs ||--o| messages : "assistant answer"
    messages ||--o{ message_sources : "citations S1..Sn"
    chunks ||--o{ message_sources : cited
    messages ||--o{ feedback : rated

    documents {
        uuid id PK
        uuid knowledge_base_id FK
        text display_name
        uuid current_version_id
        timestamptz deleted_at "tombstone"
    }
    document_versions {
        uuid id PK
        text checksum_sha256
        text blob_key
        text extraction_status
        text index_status
        int processing_revision
    }
    chunks {
        uuid id PK
        uuid version_id FK
        int ordinal
        text raw_text "shown and quoted"
        text retrieval_text "embedded, title + section header"
        text lexical_text "keyword index source (Qdrant sparse, refs ILIKE)"
        tsvector tsv "simple FTS (postgres provider)"
        jsonb pages
    }
    chat_runs {
        uuid id PK
        uuid idempotency_key
        text status
        jsonb details "timings, diagnostics, no content"
    }
```

## 9. Q&A accuracy harness

`evaluation/qa_generate.py` and `evaluation/qa_evaluate.py`, run through `./scripts/eval-qa.sh`. See
[evaluation.md](evaluation.md).

```mermaid
flowchart TB
    subgraph gen["1. generate (once per corpus change)"]
        db[("PostgreSQL<br/>published documents + chunks")] --> pick["pick 2 substantive chunks per document<br/>evenly spread"]
        pick --> author["author LLM (OpenRouter, claude-haiku-5.5)<br/>question hy/en, reference answer,<br/>verbatim quote, key facts"]
        author --> verify{"quote literally<br/>in chunk?"}
        verify -- "no (after 1 retry)" --> drop["discard"]
        verify -- yes --> jsonl[["dataset .jsonl<br/>+ 6 out-of-scope questions"]]
    end
    subgraph ev["2. evaluate (after every change)"]
        jsonl --> ret["retrieval diagnostics<br/>dense / lexical / hybrid rank of evidence chunk and source document"]
        jsonl --> rag["production RagEngine<br/>(same scope, prompts, generator as chat)"]
        rag --> det["deterministic checks<br/>status, cited source doc, cited evidence,<br/>numbers present, Armenian ratio"]
        rag --> judge["judge LLM<br/>correctness vs passage, faithfulness vs citations, language"]
        ret & det & judge --> rep[["report .json + .md<br/>overall, by language/category/KB/document,<br/>failure stage: retrieval or generation"]]
    end
```

## 10. On-demand ingest worker

Implemented 2026-12-06. The ingest worker sat idle most of the time (0 ingest jobs in 48 h) but could keep
up to 6 GB once Docling models were loaded. It now runs Celery with `--autoscale=1,0`: the parent (~70 MB)
waits on Redis, and the ingest process is forked per batch and exits about 30 s after the queue empties.
Jobs are durable in PostgreSQL and Redis (AOF), so the service can also be stopped entirely
(`STOP_WORKER_AFTER=1 ./scripts/ingest-folder.sh`). See
[improvements.md](improvements.md#5-do-the-workers-need-to-run-all-the-time).

```mermaid
flowchart LR
    up["upload or bulk-ingest"] --> pg[("jobs + outbox<br/>PostgreSQL")]
    pg --> disp["dispatcher (always on, 60 MB)"]
    disp --> q[("Redis queue 'ingest'<br/>messages wait, AOF-persisted")]
    q --> parent["worker: Celery parent<br/>always on, ~70 MB"]
    parent -- "job arrives: fork" --> child["ingest process<br/>Docling + Tesseract, up to 6 GB"]
    child -- "queue empty ~30 s: exit, memory freed" --> parent
    disp --> wm["worker-maintenance (always on, small)"]
    kube{{"Kubernetes later: KEDA on queue length,<br/>minReplicaCount 0"}} -.-> parent
```

## 11. Reconciliation: quick and deep

```mermaid
flowchart TB
    tick["dispatcher tick (every 2 s)"] --> due{"RECONCILE_INTERVAL_SECONDS<br/>(300) elapsed?"}
    due -- no --> tick
    due -- yes --> deepq{"first run after start, or<br/>RECONCILE_DEEP_INTERVAL_SECONDS<br/>(86400) elapsed?"}
    deepq -- no --> quick["reconcile job, payload deep=false"]
    deepq -- yes --> deep["reconcile job, payload deep=true"]
    quick --> q1["recover expired leases<br/>re-publish lost messages<br/>fail stale chat runs<br/>enqueue due purges"]
    deep --> q1
    deep --> d1["orphan vectors (full Qdrant scroll)<br/>orphan blobs (full volume walk)<br/>staging cleanup"]
    deep --> d2["retention: finished maintenance jobs and<br/>published outbox > 7 days, ended sessions > 30 days"]
```
