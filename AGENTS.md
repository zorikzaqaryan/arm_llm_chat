# AGENTS.md

Private RAG chat over Armenian/English PDF and DOCX documents. Answers are in Eastern Armenian, cite
`[S1]..[Sn]` sources, and only use documents the user may read. Python 3.12, hexagonal layout, Docker Compose.

## Save tokens: how to find things

1. **Code**: open [docs/agents/CODEMAP.md](docs/agents/CODEMAP.md) (~9k tokens, every module and public symbol
   with line ranges), then read only the range you need. Do not read whole large files:
   `adapters/db/repositories.py` (1.6k lines), `apps/ui/app.py`, `apps/api/cli.py`, `adapters/extract_pdf.py`.
2. **Live stack**: `./scripts/agent/status.sh` (containers, model, readiness, counts, jobs) in one call.
3. **Database facts**: `./scripts/agent/dbq.sh` lists named read-only queries (`docs`, `doc <name>`, `review`,
   `jobs`, `chat`, `timings`, `tables`, `sql "<select>"`). Schema: `migrations/sql/0001_initial.sql`.
4. **Evaluation results**: [evaluation/results/INDEX.md](evaluation/results/INDEX.md). Never read the report
   `.json` files whole (0.2–1.6 MB); use `jq '.summary.overall' <file>`.
5. **Why things are the way they are**: [docs/architecture.md](docs/architecture.md) (decisions),
   [docs/improvements.md](docs/improvements.md) (measured findings, section 0 = latest changes),
   [docs/operations.md](docs/operations.md) (runbooks), [docs/evaluation.md](docs/evaluation.md),
   [docs/security.md](docs/security.md), [docs/architecture-diagrams.md](docs/architecture-diagrams.md),
   [docs/scaling.md](docs/scaling.md) (capacity limits and the plan for large corpora),
   [ROADMAP.md](ROADMAP.md) (phased, verifiable work plan to 300 GB, with status per item).
6. Hidden from search on purpose (see `.ignore`): evaluation reports and datasets, `uv.lock`, `pdf_examples/`,
   and `armenian_language_chat.md` (original 80 KB spec; `rg -n '^#' armenian_language_chat.md` for its outline).

## Where to change what

| Task | Files |
|---|---|
| Retrieval, fusion, prompt packing, answer validation | `packages/application/rag.py` (pure logic), `packages/adapters/haystack_rag.py` (pipeline) |
| Keyword / vector search | `packages/application/sparse.py` (BM25 encoder), `packages/adapters/qdrant_lexical.py`, `packages/adapters/db/lexical.py` (references, FTS fallback), `packages/adapters/qdrant_index.py` |
| Chat flow, idempotency, release checks | `packages/application/chat.py`, `apps/api/routes_chat.py` |
| Access control | `packages/application/authorization.py`, `packages/domain/permissions.py` |
| Ingestion, jobs, reconciliation, retention | `packages/application/jobs.py`, `apps/worker/*`, `packages/adapters/celery_queue.py` |
| PDF/DOCX extraction, chunking | `packages/adapters/extract_pdf.py`, `extract_docx.py`, `packages/application/chunking.py` |
| LLM providers (Ollama, OpenAI-compatible) | `packages/adapters/llm.py` |
| Settings / dependency wiring | `packages/adapters/settings.py`, `packages/adapters/wiring.py`, `.env.example` |
| Prompts (Armenian) | `prompts/*.v2.md`; version constant `PROMPT_VERSION` in `application/rag.py` |
| API contracts / UI | `packages/contracts/v1.py`; `apps/ui/app.py`, `apps/ui/client.py` |
| Evaluation | `evaluation/qa_generate.py`, `qa_evaluate.py`, `retrieval_sweep.py`; `scripts/eval-qa.sh` |
| Local HF → Ollama generator | `scripts/import-hf-ollama.sh`, `compose.eval-local.yaml`, `docs/operations.md` (Local Hugging Face generators); skill `armchat-local-generator` |

## Invariants (do not break)

- `packages/domain`, `application`, `contracts` import no vendor SDKs (`tests/unit/test_import_boundaries.py`).
- Every search takes a server-built `AuthorizedScope`; candidates are re-checked in PostgreSQL before text is
  loaded; there is no unfiltered fallback. Answers are released only after the final scope/version check.
- Model output must match the JSON schema; cited ids must be in the supplied `S1..Sn` allowlist.
- PostgreSQL is the source of truth; Qdrant is rebuildable. Jobs are lease-fenced and idempotent.
- Generator must be a **Qwen3.5-family** model, and `LLM_TOKENIZER_REPO` must match that checkpoint (prompt
  budgets use it). Default OpenRouter: `qwen/qwen3.5-35b-a3b` with `Qwen/Qwen3.5-9B`. Ayb needs
  `Metric-AI/Ayb-0.5-9B` as the tokenizer (extra Armenian tokens); see `docs/operations.md`.
- User-facing text is Armenian. Never log or print secrets, `.env` values or document text.
- Never `git commit` or `git push`; the owner commits.

## Commands

```bash
.venv/bin/ruff check packages apps evaluation tests && .venv/bin/mypy   # lint + strict types (core only)
.venv/bin/pytest -q tests/unit                                          # ~1 s
docker compose -f compose.test.yaml build tests && docker compose -f compose.test.yaml run --rm tests \
  pytest -q tests/integration tests/security; docker compose -f compose.test.yaml down -v   # real PG/Qdrant/Redis
python3 scripts/agent/codemap.py                                        # after changing public symbols
```

Code runs from Docker images: after editing `packages/` or `apps/`, rebuild and restart before measuring
(skill `armchat-deploy`). `evaluation/` is mounted live by `scripts/eval-qa.sh`, so it needs no rebuild.

## Skills and rules

Project skills in `.cursor/skills/` (also linked at `.claude/skills/`): `armchat-deploy`, `armchat-eval`,
`armchat-debug-answer`, `armchat-retrieval-change`, `armchat-add-setting`, `armchat-ingest`.
Scoped rules in `.cursor/rules/` load only for matching files.
