# Security, privacy and practical limits

## Access model

- One workspace initially; every record and query carries `workspace_id`. Composite foreign keys
  prevent grants, sessions, documents or conversations from crossing workspaces.
- Managers read all **active** knowledge bases in their own workspace (explicit policy). Clients
  read only explicitly granted KBs. There is no global superuser that searches every workspace.
- Authorization is computed from PostgreSQL on every request and never by the LLM. Qdrant filters
  are built only inside the Qdrant adapters (dense and keyword) from an immutable `AuthorizedScope`; a missing scope is
  a typed error, an empty scope returns nothing. Every candidate is re-checked in PostgreSQL
  before its text is loaded, and again (documents + versions) before an answer is released.
- Every ACL change (grant, revoke, user disable/role change, KB archive, document delete)
  increments the workspace authorization revision. Answers from runs that straddle a relevant
  change are discarded. History redacts assistant messages whose sources are no longer readable,
  and redacted turns are excluded from future prompts.
- Inaccessible objects return 404 (no existence disclosure); forbidden capabilities return 403.

## Authentication

- Argon2id password hashing; opaque 256-bit session tokens; only SHA-256 digests are stored.
- 8-hour sessions; logout, forced revocation, disablement and password change revoke sessions.
- Login rate limits per account and per hashed client context (Redis; fails closed if Redis is
  unavailable). Unknown and wrong-password logins return the same message and similar timing.
- Temporary passwords are shown once to the manager; the user must change them before any other
  API call. No public signup, no default passwords, no browser-supplied identity headers.
- The Streamlit UI keeps the token only inside the per-session `ApiClient`; never in URLs, logs
  or shared caches. XSRF protection stays on; usage statistics are disabled.

## Untrusted documents

- Type sniffing (PDF header / DOCX zip structure), executables rejected, macro-enabled Office files
  rejected, zip-bomb ratio/size/entry limits, page limit, 50 MiB default size limit, storage quota.
- Password-protected PDFs are rejected; no passwords are stored. Owner-restriction-only PDFs are
  accepted (they open without a password).
- Parsing runs in the non-root worker container with memory/CPU limits, a read-only root
  filesystem, no Docker socket and no internet. Tesseract runs as a fixed-argv subprocess with a
  timeout. Rendered pages are pixel-capped.
- Document text and titles are passed to the model only inside `<source>` data blocks; the system
  prompt instructs the model to ignore embedded instructions. The model has no tools, and its
  output can only cite server-assigned markers (schema enum + allowlist validation).

## Logging and telemetry

- JSON logs with request/run/job IDs. No passwords, tokens, document text, prompts or answers.
  Query strings and request bodies are not logged; connection strings are redacted.
- Telemetry is disabled for Haystack (`HAYSTACK_TELEMETRY_ENABLED=False`), Hugging Face, Qdrant
  and Streamlit. `OLLAMA_NO_CLOUD=1`; cloud model tags and `:latest` tags are rejected at startup.

## Network exposure

- Default Compose publishes only the UI on `127.0.0.1`. PostgreSQL, Redis, Qdrant, the embedding
  service and Ollama have no published ports and sit on an internal network.
- Exposing the UI beyond localhost requires TLS, a reverse proxy, firewall rules and should be
  combined with an identity provider; the login screen alone is not a perimeter.
- Ollama is attached to the `egress` network so `model-init` can pull models. To run fully
  offline after provisioning, remove `egress` from the `ollama` service (override file) and
  restart; already-installed models keep working.
- Mac native mode reaches host Ollama via `host.docker.internal`; keep host Ollama bound to
  `127.0.0.1` (do not set `OLLAMA_HOST=0.0.0.0` on a LAN).

## OpenRouter (hosted generator) mode

- `./scripts/up-openrouter.sh` sends the system prompt, the user question and retrieved document
  excerpts to OpenRouter. Embeddings, PostgreSQL, Qdrant and blob storage stay on the host.
- `LLM_OPENAI_EXTRA_BODY` sets `provider.data_collection` to `deny` so routing prefers providers
  that do not retain or train on prompts. Combined with `require_parameters` and a pinned provider
  order, this is the strictest practical OpenRouter privacy profile; it does not remove the need to
  trust the chosen providers and OpenRouter itself.
- Do not enable this mode for classified or strictly on-prem corpora without an explicit risk
  acceptance. Default Compose keeps the generator on local Ollama with no document text egress.

## Deletion, backups and what cannot be recalled

- Deleting a document tombstones it immediately (hidden from retrieval, sources, previews and
  history), increments the revision, cancels in-flight jobs and enqueues a purge that removes
  vectors, chunks, pages, extraction artifacts and unreferenced original bytes
  (`DELETED_DOCUMENT_RETENTION_DAYS`, default 0).
- Backups created earlier still contain the bytes until they expire; deletion does not reach into
  existing backups. Answers or files already delivered or downloaded cannot be recalled.
- Audit metadata (who/what/when, no content) is kept under its own retention.
- Vectors are not anonymization: treat Qdrant volumes and snapshots as sensitive as the documents.
  The keyword collection holds hashed term frequencies of every chunk, which can be matched against
  guessed words.
- Use full-disk encryption on the host and protect backup storage separately from secrets.

## Known limitations

- Single host; no high availability.
- Redis has no password (internal network only); add an ACL secret if the network is shared.
- Superseded versions' chunk text is retained for historic citations until the document is deleted.
- Keyword ranking uses one Qdrant collection for all workspaces, and IDF (term rarity) is computed across
  it. Filters still limit results to the caller's scope. But the ranking order of a user's own results
  shifts slightly with how often a term occurs in other workspaces, a minor statistics side channel.
  Deployments that need strict tenant isolation should use one collection per workspace, or
  `LEXICAL_PROVIDER=postgres`.
- Citation existence is validated; semantic support is measured by evaluation, not guaranteed.
