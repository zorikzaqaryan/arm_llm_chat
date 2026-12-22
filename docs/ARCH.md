Document text lives in three places, for different jobs:

PostgreSQL chunks — the text the chat actually searches and quotes
raw_text — cleaned source text
retrieval_text — what was embedded
lexical_text — normalized text for keyword search
PostgreSQL document_pages — per-page text from extraction (OCR / layout), used for review and reprocessing
Blob volume (/data/blobs, ~110 MB here) — originals and extraction artifacts
ws/… — original PDF/DOCX files (document_versions.blob_key)
artifacts/… — full extraction JSON (document_versions.artifact_key, ~11 MB)
Not in Qdrant: Qdrant holds dense (and sparse keyword) vectors plus ids/payload for filtering. Full chunk text is loaded from PostgreSQL after search, after the ACL re-check.

So: originals on disk, searchable/citable text in Postgres chunks, page-level extraction in document_pages.


-----
There was no Postgres UI before. I added Adminer on loopback only and started it.

Open http://127.0.0.1:8081

Field	Value
System	PostgreSQL
Server	postgres
Database	armchat
Username (preferred)	armchat_app
Password	vzzIjZbwwbDhHUiLE75MnY6jvOhO2FExgjdpBTL9NUc


----


What each one does:

Store	Role
PostgreSQL	Source of truth: chunk text, pages, ACL, jobs. After search, text is loaded from here and access is re-checked.
Blob volume	Original PDFs/DOCX (~300 GB of files would live here, not in Postgres).
Qdrant	Fast similarity search over 1024‑d embeddings (and sparse keyword vectors). It does not store the document text you quote.
Without Qdrant you’d only have keyword/SQL search. That misses paraphrases and cross‑language matches, and we already measured PostgreSQL full‑text search falling apart as the corpus grows (slow past ~0.5 GB of PDFs, timeouts around ~15 GB). That’s why keyword ranking moved into Qdrant.

Can PostgreSQL handle 300 GB of Armenian text files?

The PDF files themselves: no need to put them in Postgres. Keep them on disk (blobs). Postgres only needs derived text.
Chunk/page text for 300 GB of PDFs: roughly ~120 GB in PostgreSQL (from measured ~6.4 KB/chunk × ~16.5M chunks). That can work with a bigger machine (more RAM, disk, tuning) — it’s “large but normal” for Postgres.
What Postgres cannot replace: approximate nearest‑neighbor search over millions of 1024‑d vectors. That’s what Qdrant (HNSW) is for. Doing that in Postgres would be slow and RAM‑heavy compared to a vector engine.
Short version: keep Postgres for text + permissions; keep Qdrant for “find similar chunks in milliseconds.” For 300 GB of PDFs, plan ~120 GB Postgres + a quantized Qdrant (not “replace Qdrant with Postgres”). Details are in docs/scaling.md and ROADMAP.md.

---------

