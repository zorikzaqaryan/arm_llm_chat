# Verification report

Date: 2026-12-02. Host: Apple M1 Max (64 GB), Docker Desktop 29.8 with a linux/arm64 VM
(10 vCPU, ~21 GB after raising the memory limit). **No GPU was used** (Docker on macOS cannot use
Apple GPUs; no NVIDIA hardware available). Everything below was actually executed unless marked
otherwise.

## What ran, and how

| Check | Path | Result |
|---|---|---|
| Lint (`ruff check`) and format | local | clean |
| Static typing (`mypy --strict` on domain, contracts, application) | local | no issues (21 files) |
| Unit tests (Armenian segmentation/normalization, chunking limits/overlap/page joins, RRF, selection, packing, output validation, policy, settings, blob store, extraction routing, import boundaries) | local + container | 80 passed |
| Integration tests, **real PostgreSQL 17 / Qdrant 1.20 / Redis 8 / Tesseract 5.5 hye**, fake model services | `compose.test.yaml` | 13 passed (pdfium extractor) |
| Same pipeline tests with the **real Docling** extractor (offline, provisioned models) | `compose.test.yaml` + models volume | 13 passed |
| Security regression tests (cross-client markers, forged IDs, cross-workspace, empty scope, revocation mid-generation, history redaction, stale vectors after deletion, prompt injection, invalid citations, idempotency, sessions, HTTP error shape, rate limiting, operator-only settings, inference-failure reporting) | `compose.test.yaml` | 21 passed |
| Streamlit AppTest (login error, role navigation, two-session isolation) | local + container | 3 passed |
| Full suite total | `compose.test.yaml` | **119 passed** |
| Compose validation: base, GPU, Mac-external, test | `docker compose config` | valid; Mac override removes bundled Ollama and its dependency |
| Image build: backend, worker, embedding, UI | `docker compose build` | built; UI image has no PyTorch/DB driver; backend has no PyTorch/Docling |

## Real-stack checks (real models, real services)

| Check | Result |
|---|---|
| `migrate` with separate migration role | schema created; runtime role has DML only (no TRUNCATE/CREATE) |
| `model-init` | ATE-2-large @49cbcc0e (MIT), Qwen3.5-9B tokenizer/template @c2022362, Docling layout/table models, `qwen3.5:9b` digest `56671c2a…` (Q4_K_M, Apache-2.0) → `armenian-chat-v1` with `num_ctx=8192`; manifest written |
| `bootstrap-manager` | created once; second run refused |
| Health | `/health/ready` reports `degraded` + `chat: unavailable` while the model was missing, `ok` afterwards |
| Embedding service | 1024-dim normalized vectors; query↔relevant passage cosine 0.733 vs 0.478 for an unrelated one; over-limit input → 422 `input_too_long` |
| Ingest smoke: 37-page Armenian law (`pdf_examples/`) through API → outbox → Celery → Docling → chunker → embeddings → Qdrant → publish | `ready` in 4 min 51 s (incl. Docling cold start); 144 chunks, 91–496 embedding tokens (limit 512), 48 cross-page chunks |
| Reindex (new processing revision) | old version stayed current during processing; atomic switch; old version `superseded`; its vectors removed by cleanup (0 left), new version 144 vectors |
| Retrieval diagnostic | question on payment timing → Articles 22/23 (pages 14–16) at ranks 1–2, both branches, 448 ms |
| `model-smoke` (fixed gold evidence, real Qwen) | answered correctly with citation `S1`; abstained correctly on the unanswerable question; **local prompt token count = provider count (1346 = 1346)** |
| End-to-end over HTTP (`evaluation.e2e_smoke`) | 3/3 correct: two cited answers with the exact page (14 and 7) and article; the off-topic question abstained; recovery endpoint returned `succeeded` |
| Browser check of the Streamlit UI | login, history with `[S1]` markers, source panel with excerpt, authenticated page preview, documents page; screenshots taken during the session |
| Backup + isolated restore verification | checksums verified; restored scratch database reproduced the identical access matrix |

## Measured quality (pilot, NOT a benchmark)

Dataset: `evaluation/datasets/pilot_law_ho63n_v1.jsonl` — 18 answerable + 3 unanswerable questions
about one law, **drafted by the implementing AI and not yet human-reviewed**; every expected
evidence string was verified to exist in the indexed text. One document only, so cross-document
retrieval is untested. These numbers do not establish the spec's acceptance targets.

Retrieval (all 18 answerable items, real ATE-2 + Qdrant + PostgreSQL, scope = manager):

| Variant | Recall@5 | Recall@20 | MRR | nDCG@10 | p50 latency |
|---|---|---|---|---|---|
| Dense only | 1.000 | 1.000 | 0.847 | 0.804 | 210 ms |
| Lexical only | 0.944 | 0.944 | 0.645 | 0.724 | 242 ms |
| Hybrid (RRF k=60) | 1.000 | 1.000 | 0.829 | 0.807 | 463 ms |

The lexical miss is the question "what is this law's number?" (no lexical overlap with the answer).
On this small single-document set hybrid did not beat dense-only on MRR; a larger multi-document
dataset is needed before changing the default.

Generation (held-out split, real `armenian-chat-v1`, CPU):

9 held-out items (7 answerable, 2 unanswerable), full RAG pipeline
(retrieval → packing → structured generation → validation), `LLM_TIMEOUT_SECONDS=1200`:

| Metric | Value |
|---|---|
| Status accuracy (answer vs abstain) | 9/9 (1.000) |
| Answers containing all expected facts | 7/7 (1.000) |
| Answers whose cited evidence contains the expected passage | 7/7 (1.000) |
| False abstentions | 0/7 |
| Correct abstentions on unanswerable questions | 2/2 |
| Repairs / infrastructure errors | 0 / 0 |
| Prompt tokens per question (local count) | 6,494–6,890 of 6,912 available |
| Latency per question, p50 / max | 453 s / 615 s (CPU only) |

Raw results: `evaluation/results/pilot_v1_retrieval.json`, `evaluation/results/pilot_v1_generation_heldout.json`.
Seven answerable items are far too few to estimate supported-citation rates with confidence;
treat this as a functional check that the real model follows the evidence-only, cite-or-abstain
contract on this document, not as an accuracy estimate.

## Defects found and fixed during verification

- Upload finalization failed across Docker volumes (`EXDEV`); staging moved into the blob volume.
- `torchvision` from PyPI did not match the CPU `torch` build (`torchvision::nms` missing), which
  silently disabled Docling's layout model; both now come from the PyTorch CPU index.
- `OMP_THREAD_LIMIT=1` in the worker image made PyTorch spin indefinitely; removed (Tesseract gets
  its thread limit per subprocess only).
- Docling returned flat heading levels, merged chapter titles and dropped legal clause numbers;
  levels re-derived, markers restored, merged heading/body blocks split.
- Sparse scanned pages were classified as blank by a too-coarse ink probe; probe now renders at
  72 DPI with a lower threshold.
- Haystack wrapped domain errors in `PipelineRuntimeError`, so an inference timeout would have
  surfaced as a generic error; errors are now unwrapped and covered by a test.
- The test fixture's lines ran past the page edge (only visible to pdfium); fixtures now wrap text
  within margins and assert it.

## Mac native-Ollama mode (verified 2026-12-03)

`scripts/up-mac.sh` with Homebrew Ollama 0.40.19 (same model blobs, digest `a82207ad…`):
`ollama ps` reports 100% GPU; two real questions over HTTP answered with correct citations in
35.3 s and 31.3 s (vs 7–10 min CPU-only in Docker).

## Observed limitations (open)

- **CPU latency**: with ~6,300–6,900 prompt tokens (Armenian is ~3× more expensive in the Qwen
  tokenizer than in ATE-2), one answer takes 7–10 minutes on this CPU-only setup. Long-prompt
  evaluation measured ~15 tokens/s, short-prompt warm evaluation ~130 tokens/s, generation
  4–5 tokens/s. Interactive use needs a GPU host or the Mac native-Ollama mode (not run here).
- **OCR**: real Tesseract `hye` output on the synthetic scan was near-perfect except `ժ`→`Ժ` case
  confusions; no character-error-rate measurement on real scanned user documents yet.
- **Docling reading order**: one passage of the law (Article 7, pages 6–7) came out with spliced
  sentence order. Not yet compared systematically against the pdfium path.
- **Extraction structure**: a few non-heading lines in the law were labeled as section headings
  (a definition list item, a wrapped article title, a formula fragment).
- GPU mode is configured but **not verified** (no NVIDIA hardware). Mac native-Ollama mode was
  validated as configuration only.
- Reranker, query rewriting, Ayb evaluation and BGE-M3 comparison are implemented or documented but
  not evaluated.
- The quality dataset must be replaced or extended by 100–200 human-reviewed questions from
  representative documents before the spec's targets (Recall@20 ≥ 90 %, supported citations
  ≥ 95 %) can be claimed.

## Reproduce

```bash
docker compose -f compose.test.yaml build tests && docker compose -f compose.test.yaml run --rm tests pytest -q
docker compose run --rm api python -m api.cli model-smoke
docker compose run --rm -v "$PWD/pdf_examples:/in:ro" api python -m api.cli ingest-smoke --username manager --file /in/<law>.pdf --kb "Օրենքներ"
docker compose run --rm -v "$PWD/evaluation:/eval:ro" -v "$PWD/evaluation/results/local:/results" api \
  python -m evaluation.runner --dataset /eval/datasets/pilot_law_ho63n_v1.jsonl --username manager --out /results/r.json [--generate --split heldout]
docker compose run --rm ops backup && docker compose run --rm ops restore-verify --backup /backups/<stamp>
```
