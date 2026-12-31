---
name: armchat-reimport
description: Replaces the whole document corpus of the Armenian document chat - backs up, cleans PostgreSQL, Qdrant and stored files, imports a folder with all subfolders, detects duplicate files and duplicate texts, and verifies the result. Use when the user changed the test data, wants to clean old data, start from an empty corpus, or re-import everything.
---

# Replace the corpus

```bash
./scripts/reimport-docs.sh --dry-run                    # what would be deleted and imported; changes nothing
caffeinate -i -s ./scripts/reimport-docs.sh             # asks for "yes"; default folder pdf_examples/FSM-docs
caffeinate -i -s ./scripts/reimport-docs.sh --yes --gpu --workers 4 <folder>   # fastest on this Mac
./scripts/reimport-docs.sh --import-only <folder>       # keep everything, add new files / resume after a stop
```

**It deletes data.** Show the user the dry run first unless they already asked for the clean-up. A backup
(PostgreSQL and stored files) is made first; restore: `docs/operations.md`.

| Kept | Deleted |
|---|---|
| users, workspaces, knowledge bases, access grants, chat history (`--with-chats` deletes it too) | documents, versions, chunks, jobs, stored files, all points in both Qdrant collections |

Old knowledge bases that end up empty are archived. Each top-level subfolder becomes a knowledge base; deeper
folders are included and the nearest folder name is put in the title ("Նախադեպեր 2009 — Նախադեպ N 1.pdf").

If code or migrations changed, first build, run `docker compose run --rm migrate` and recreate the services
(skill `armchat-deploy`): the script never recreates containers, so the generator mode is not switched.

## Duplicates

| Found by | Column | Result |
|---|---|---|
| same bytes | `document_versions.checksum_sha256` (the file SHA-256) | upload returns the existing document, nothing is stored |
| same text, other bytes | `document_versions.normalized_text_sha256` | stored with status `duplicate` and `duplicate_of_document_id`, not indexed |

Both apply within one knowledge base. When the original is deleted, replaced or fails, a duplicate is indexed
in its place. The text hash ignores case, whitespace and ligatures, but not digits or punctuation.

## Check the result

The last step prints a report; exit 1 means a missing or failed file, or PostgreSQL and Qdrant disagree.
Rerun it: `docker compose run --rm -v "$PWD/<folder>:/in:ro" api python -m api.cli verify-corpus --dir /in`.

- `needs_review`: scanned pages with low OCR confidence stay invisible until a manager accepts them
  (skill `armchat-ingest`).
- Speed: `--gpu` matters most. In Docker the embedding service manages ~1.8 s per chunk for all workers
  together; on the Mac GPU ~0.04 s (same vectors, `scripts/embed-host.sh`). Then text extraction is the limit,
  about 4.5 s per PDF page and worker. Each worker needs up to 6 GB.
- After a new corpus, run the retrieval check of skill `armchat-eval` before judging answers. Old datasets
  that refer to removed documents are not usable.
