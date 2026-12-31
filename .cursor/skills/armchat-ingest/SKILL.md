---
name: armchat-ingest
description: Imports PDF/DOCX documents into the Armenian document chat, tracks ingestion jobs, handles OCR review and the on-demand ingest worker. Use when the user wants to add, re-index, delete or check the status of documents, or asks why a document is not searchable.
---

# Ingest documents

To replace the whole corpus (clean old data, import new), use skill `armchat-reimport`.

## Bulk import a folder

Each subfolder becomes a knowledge base; root files go to "Օրենքներ". Re-running skips unchanged files.

```bash
./scripts/ingest-folder.sh <folder> manager                  # starts the worker if needed, waits for jobs
STOP_WORKER_AFTER=1 ./scripts/ingest-folder.sh <folder>      # stop the ingest worker afterwards
```

One file into a chosen KB: `docker compose run --rm -v "$PWD/<dir>:/in:ro" api python -m api.cli ingest-smoke --username manager --kb "<KB>" --file "/in/<file>.pdf"`.

## Track

```bash
./scripts/agent/status.sh                    # jobs_active, versions_needing_review
./scripts/agent/dbq.sh doc "<name>"          # versions, pages by method (native/ocr/empty), jobs
./scripts/agent/dbq.sh jobs                  # slowest ingest jobs
docker compose logs worker --since 30m | grep -E "Scaling|received|extracted|finished"
```

Statuses: `published` = searchable. `duplicate` = same text as another document in the KB; stored, not indexed. `needs_review` = low OCR confidence; invisible until a manager
acknowledges it: in the UI documents list, press «Վերանայել» on the document, check the pages, tick the
confirmation; or via
`POST /api/v1/documents/{doc}/versions/{ver}/acknowledge-review`. `failed` has `error_code`.

## Worker behaviour

`worker` runs Celery with `--autoscale=1,0`. Idle is ~70 MB; a process with Docling/Tesseract (1.5–6 GB) is
forked per batch and exits ~30 s after the queue empties. If the worker is stopped, uploads wait as
`queued`; they are not lost.

## Expect

About 24 s per typical document. Chart-heavy PDFs can take ~50 s/page (Docling table model on CPU). OCR uses
`OCR_LANGUAGES` (currently `hye+eng`).
