# Data re-import and Qwen benchmark: work log

Source data: `pdf_examples/FSM-docs` (293 files: 265 PDF, 28 DOCX, all subfolders).
Test questions: `~/Documents/LLM_CHAT_DATA_EVAL/FSM-Eval-Kit` (72 scenarios, 2,800 lookups).
Status values: `todo`, `doing`, `done`, `blocked`. Results are filled in only from real runs.

| # | Step | Status |
|---|---|---|
| 1 | Investigate the new data, the eval kit and the live stack | done |
| 2 | Store file and normalized-text hashes; detect both kinds of duplicates | done |
| 3 | Reset + re-import script and skill | done |
| 4 | Back up, clean PostgreSQL / Qdrant / files, import, verify | done |
| 5 | Change the evals to the new questions | done |
| 6 | Check retrieval on the new corpus | done |
| 7 | Benchmark Qwen versions, save results, recommend one | done |
| 8 | Update docs, run all checks | done |

## 1. Findings

- All 293 files match the eval kit manifest by path and SHA-256. The eval therefore finds documents by file
  hash, and stays valid after every re-import (database ids change, hashes do not).
- Duplicates: 7 byte-identical copies, and one group of 7 regulation files with equal text but different
  bytes (6 surplus). 13 surplus files in total, each inside one knowledge base.
- `document_versions.checksum_sha256` already is the file SHA-256. Only the text hash was missing.
- 185 files share 34 file names (`Նախադեպ N 1.pdf` exists for many years). The importer kept only the file
  name, so the year was lost in titles, citations and embeddings.
- `Decision_480L.pdf` and `UBPR.pdf` use a legacy Armenian encoding; `վարկանիշային կազմակերպություններ.pdf`
  is a scan. These three need a check after import.
- The old generated dataset `qa_fsm_laws_v1.jsonl` was written from documents that are now removed. Its
  results stay as history and are not comparable with new ones.

## 2. Decisions

- Byte-identical file in the same knowledge base: skipped at upload and listed in the import report.
- Same text, different bytes, same knowledge base: stored with status `duplicate`, not indexed, linked to the
  original. If the original is deleted or replaced, its duplicates are processed again, so no content is lost.
- Duplicates are never matched across knowledge bases: access is granted per knowledge base.
- Titles include the parent folder: `Նախադեպեր 2009 — Նախադեպ N 1.pdf`.
- The reset keeps users, workspaces, knowledge bases with their grants, and (by default) chat history. A
  backup is taken first.

## 6. Benchmark results (2026-12-30)

Judge `anthropic/claude-haiku-5.5`. Score: full 1, partial 0.5, wrong or critical 0. Critical = a dangerous error.
End to end = the real chat; known evidence = the model is given the right text. Lookup is a sample of 120 of 2,800.

| Model | Scenarios e2e (72) | Lookup e2e (120) | Known evidence (64) | Critical errors, both e2e | p50 s, scenarios | USD / 1000 answers, scenarios |
|---|---|---|---|---|---|---|
| **qwen4-max** | **0.778** | **0.879** | **0.953** | **1** | 8.8 | 14.86 |
| qwen3.8-flash | 0.688 | 0.838 | 0.883 | 5 | 5.2 | 1.40 |
| qwen4-35b-a3b | 0.694 | 0.779 | 0.906 | 8 | 3.4 | 0.68 |
| qwen3.6-27b | 0.688 | 0.800 | 0.883 | 6 | 2.8 | 5.00 |
| qwen3.8-27b | 0.688 | 0.787 | 0.844 | 5 | 2.8 | 1.43 |
| qwen3.5-27b | 0.694 | 0.758 | 0.891 | 3 | 9.2 | 3.62 |
| qwen3.6-35b-a3b | 0.604 | 0.779 | 0.820 | 7 | 1.9 | 1.32 |
| qwen3.5-35b-a3b (OpenRouter default) | 0.604 | 0.713 | 0.695 | 4 | 2.8 | 1.43 |
| qwen3.5-397b-a17b | 0.660 | not run | 0.812 | 5 (scenarios only) | 5.6 | 5.77 |
| qwen3.5-9b | 0.618 | 0.654 | 0.742 | 26 | 5.1 | 0.75 |
| Ayb-0.5-9B, local MLX | 0.500 | not run | not run | 12 (scenarios only) | 23.1 | local |

**Only self-hostable models are candidates** (owner's requirement: open weights, not too heavy). Not candidates:
`qwen4-max` and `qwen3.8-flash` (no published weights listed), `qwen3.5-397b-a17b` (403B parameters). Their rows stay
as reference only.

**Recommendation: `qwen/qwen3.6-27b`**, by a small margin. It beats the current default 28 to 10 over both suites
(p=0.005). `qwen4-35b-a3b`, `qwen3.8-27b` and `qwen3.5-27b` are statistically tied with it, so server memory and speed
can decide. Hosted runs excluded 4-bit copies: measure again if the server will run a 4-bit version.

- Search now limits quality more than the model: 20 of the 21 questions where `qwen4-max` loses points miss
  evidence, and it scores 1.0 whenever all the evidence reaches the prompt.
- Eleven scenarios score 0 with all ten hosted models. Four are Armenian in Latin letters (S066, S067, S068, S072),
  two need regulation 8/07, which waits for review (S026, S027).
- Second judge `google/gemini-4-hydrogen`: only 203 of 360 answers graded (invalid JSON, then OpenRouter credit ran
  out), so it is an agreement check, not a second ranking. It agreed on 200 of 203; excluding answers the chat
  declined, 149 of 152. It cost about $9.04. Do not repeat it without a cost limit.
- The reference answers have no legal sign-off.

Tables with intervals and topics: `evaluation/results/kit_compare_*.md`; all runs: `evaluation/results/INDEX.md`.
The default model was **not** changed: this is the owner's decision.

## 7. Import and search results

- 2026-12-30 import: 293 files, 278 published (8,611 chunks), 7 same-bytes and 6 same-text duplicates, 2
  waiting for review, 0 missing, 0 failed. PostgreSQL and Qdrant agree. Backup of the old state:
  `/backups/20261230T165558Z`.
- 2027-01-02 live corpus: 281 published documents, 10,535 chunks, 6 same-text duplicates unpublished.
  8/05 and 8/07 are published and still carry 8 OCR review pages. The ԱՊՊԱ law is published in the
  banking knowledge base.
- Waiting for review at first import: 8/07 (only page 18, an empty table form) and 8/05 (7 scanned pages
  with low OCR confidence).
- Keyword search: exact references that fill the whole result list (a year, a common name) are now ignored, and
  `RRF_LEXICAL_WEIGHT` is 0.6 instead of 0.3. Lookup evidence@10 0.763 → 0.809 (2,800 questions); scenarios
  0.706 → 0.703, unchanged within noise.
- Weak spots: consumer credit (clients write "վարկ", the law says "կրեդիտ") and Latin-letter Armenian.

## 8. Steps 1-3: better search, stricter prompt, answer check (2026-12-31)

Search results are in `docs/improvements.md` section 0. New held-out questions: `fresh_client.jsonl` (45 client
questions with an answer in the archive or a missing case, plus 2 that need a clarifying question) and
`fresh_lookup.jsonl` (120). Do not tune on them.

Measured on `qwen3.6-27b`. The live chat was not changed.

| Set | Before | After | Critical errors |
|---|---|---|---|
| Scenarios (72) | 0.688 | 0.819 | 4 → 2 |
| Lookup sample (120) | 0.800 | 0.842 | 2 → 1 |
| New client questions (47) | 0.628 | 0.702 | 3 → 7 |
| New lookups (120) | 0.783 | 0.846 | 3 → 1 |

Only the scenario gain is significant (p=0.035). The new client questions are the held-out check: the score rose,
and critical errors rose with it, so the change is not deployed. A first after-run also rewrote Russian questions
and lost a question the old chat answered; Russian questions are no longer rewritten. Reports:
`evaluation/results/local/bench/before-*`, `after2-*`, and `after-lookup_sample` / `after-fresh_lookup`.
