# Q&A accuracy evaluation

## FSM kit: the current evaluation (since 2026-12-30)

`evaluation/datasets/fsm_kit_v1/`: `scenarios` (73 realistic questions, some to be declined or clarified),
`lookup` (2,800 fact questions) and `lookup_sample` (120 of them). Evidence is keyed by file SHA-256, so it
survives a re-import. Report the two suites separately. The answers have no legal sign-off.

Answer quality is `scenarios` plus held-out `fresh_client`, Armenian letters only. `fresh_client` has 61
reviewed Armenian items after the P2 coverage add. `lookup`, `tune_lookup`, `lookup_sample` and
`fresh_lookup` measure search. A paid lookup e2e run is optional and must be labeled extractive lookup;
never average it with scenarios. Continuation items are dropped from scored and tuned lookup runs.
`lookup_500.jsonl` is a diagnostic subset of `lookup` (overlaps `tune_lookup` by 102 ids).
The live corpus is 281 published documents and 10,535 chunks. Six same-text regulation copies have
no current version and stay out of the index. Quarantine is empty. `MANIFEST.json` is the scored
configuration: corpus fingerprint, dataset SHA-256 values, eligible Armenian counts, held-out files,
and the continuation exclusion. Official `kit` runs execute preflight and stop when the fingerprint,
quote coverage, review sidecar, or index counts disagree. `--diagnostic` keeps the run going and
marks the report non-official. Local samples under `evaluation/results/local/` are diagnostic.
`fresh_lookup` is held out from `lookup_sample` and `tune_lookup`; every one of its 120 rows is also
in `lookup.jsonl`. Headline Armenian scores on local `qwen3.6:27b`, measured before the later lookup
fixes, are 0.869 on 65 scenarios (0 critical) and 0.672 on 61 `fresh_client` items (9 critical).
`scenarios.jsonl` now has 66 Armenian items after `S073`; those headline scores were not rerun.
Those headline runs used the questions as they stood on 2027-01-01. S035 was later corrected because
the question used `8,582.19`, which is not in the source. A 2027-01-01 extractive lookup run of 100
new random Armenian questions scored 0.895, with 1 critical error. A later random 200 scored 0.927, with
2 critical errors. Those lookup runs are search diagnostics, not the headline answer-quality score.

```bash
D=evaluation/datasets/fsm_kit_v1; R=evaluation/results/local
./scripts/eval-qa.sh kit-manifest --check --dataset $D/scenarios.jsonl --out $R/preflight_scenarios.json
./scripts/eval-qa.sh kit-validate --dataset $D/lookup_sample.jsonl --out $R/validate_lookup_sample.json
./scripts/eval-qa.sh kit --mode retrieval --dataset $D/lookup.jsonl --out $R/retrieval.json      # search only, no LLM
./scripts/eval-qa.sh kit --mode oracle --dataset $D/scenarios.jsonl --generator-model qwen/<m> --out $R/o.json
EVAL_LOCAL_GENERATOR=1 ./scripts/eval-qa.sh kit --mode e2e --dataset $D/scenarios.jsonl --concurrency 1 --out $R/e.json
EVAL_LIVE_CODE=1 ./scripts/eval-qa.sh kit-ablation --out evaluation/results/local/step1/ablation.json # search settings, working tree
./scripts/eval-qa.sh kit-fusion --help                                                          # fusion weights
.venv/bin/python -m evaluation.kit_compare --baseline qwen/qwen3.5-35b-a3b $R/a.json $R/b.json    # significance
```

- `oracle` gives the model the right text (model quality only), `e2e` is the real chat.
- Current generator for tests: local Ollama `qwen3.6:27b` (`EVAL_LOCAL_GENERATOR=1`). Do not switch the live chat back to Ayb.
- Headline scores use `--language hy` (the default). `--language all` keeps Latin-letter and Russian rows as diagnostics.
- Quarantined ids in `quarantine.jsonl` are skipped unless `--include-quarantine`. Official runs already execute preflight.
- Stale pilot and generated datasets are in `evaluation/datasets/archive/`.
- `--resume` retries failed rows; `--rejudge <rows.jsonl> --judge-model <m>` grades stored answers again. Try a new
  judge on 5 answers and read `cost_usd` first: one cost about $9 for 203 usable grades.
- `.rows.jsonl` files hold document excerpts: keep them in `evaluation/results/local/`.

## Earlier tools

The datasets of these tools refer to documents removed on 2026-12-30; generate new ones before using them.

Two evaluation tools exist:

| Tool | Dataset | Measures |
|---|---|---|
| `evaluation/runner.py` | hand-written (`datasets/pilot_law_ho63n_v1.jsonl`, one law, 21 items) | retrieval recall/MRR/nDCG; optional generation with substring fact checks |
| `evaluation/qa_generate.py` + `evaluation/qa_evaluate.py` | generated from every indexed document | retrieval rank of the evidence chunk and source document, real RAG answers, deterministic checks and an LLM judge, per document |

This page covers the second one. It runs against the live stack in OpenRouter mode. The author and judge
model is a separate OpenRouter model (default `anthropic/claude-haiku-5.5`), so answers are not graded
by the model that wrote them.

## Quick start

```bash
./scripts/up-openrouter.sh            # stack running with OPENROUTER_API_KEY in .env

# 1. Write test cases from the indexed documents (2 passages per document, Armenian + English questions)
./scripts/eval-qa.sh generate --out evaluation/datasets/generated/qa_fsm_laws_v1.jsonl --per-doc 2 --languages hy,en

# 2. Run them through the real chat pipeline and grade the answers
./scripts/eval-qa.sh evaluate --dataset evaluation/datasets/generated/qa_fsm_laws_v1.jsonl \
    --out evaluation/results/local/qa_fsm_laws_v1.json --concurrency 6

# Compare another generator on the same items (OpenRouter mode only)
./scripts/eval-qa.sh evaluate --dataset evaluation/datasets/generated/qa_fsm_laws_v1.jsonl \
    --language hy --split heldout --generator-model qwen/qwen3.6-flash \
    --out evaluation/results/local/qa_hy_heldout_qwen36flash.json

# Local Ayb-0.5-9B via host MLX (judge still on OpenRouter). See operations.md "Local Hugging Face generators".
EVAL_AYB_MLX=1 caffeinate -i -s ./scripts/eval-qa.sh evaluate \
    --dataset evaluation/datasets/generated/qa_fsm_laws_v1.jsonl \
    --split heldout --language hy --concurrency 1 \
    --out evaluation/results/local/qa_hy_heldout_ayb.json

# Retrieval only, no LLM cost: dense, PostgreSQL FTS and Qdrant sparse (+ references), alone and fused
./scripts/eval-qa.sh sweep --dataset evaluation/datasets/generated/qa_fsm_laws_v1.jsonl \
    --out evaluation/results/local/retrieval_sweep.json          # --with-trigram adds the slow pg_trgm variants

# Keyword encoder configurations (one temporary Qdrant collection per document-side configuration)
./scripts/eval-qa.sh tune-sparse --dataset evaluation/datasets/generated/qa_fsm_laws_v1.jsonl \
    --out evaluation/results/local/sparse_tuning.json --config '{}' --config '{"b": 0.3}'
```

The sweep and tuning scripts run the installed `packages/` of the api image. To try an encoder change before
rebuilding, add `-v "$PWD/packages:/app/packages" -e PYTHONPATH=/app/packages:/app` to the
`docker compose run` line in `scripts/eval-qa.sh`.

Outputs, next to `--out`:

- `<name>.json`: environment (model digests, prompt hash, settings), summary, every item;
- `<name>.md`: readable report (headline metrics, breakdowns, weakest documents, failed items with the judge's reason);
- `<name>.rows.jsonl`: one row per item, written as it completes. `--resume` continues an interrupted run.

Useful options. `generate`: `--kb <title>` (repeatable), `--max-docs`, `--per-doc`, `--min-tokens`,
`--author-model`. `evaluate`: `--limit`, `--split tuning|heldout`, `--language hy|en`, `--judge-model`,
`--no-judge`. Models can also be set with `EVAL_AUTHOR_MODEL`, `EVAL_JUDGE_MODEL` or `EVAL_MODEL` in `.env`.
`EVAL_USERNAME` selects the manager account (default `manager`).

## How test cases are written

For each published document, `qa_generate` takes up to `--per-doc` chunks of at least `--min-tokens`
tokens, evenly spread across the document. Very short documents use their longest chunk. For each chunk the
author model returns:

- `question_hy` / `question_en`: a specific question a user would ask. It names the law, period or case so it
  can be told apart from similar documents;
- `answer_hy`: a reference answer from the passage only;
- `evidence_quote`: a verbatim substring of the passage. If it is not literally in the chunk (after
  normalization), the model gets one retry. Items that still fail are discarded;
- `key_facts`: short values such as numbers, dates or amounts. Only facts found in the passage are kept;
- `category`: number, date, definition, procedure, entity or fact.

Six out-of-scope questions (sport, cooking, geography, etc.) are added to test abstention. Items get a
deterministic `tuning` / `heldout` split (30% held out), so prompt or retrieval tuning can stay off the
held-out set.

Generated items are `ai-drafted-unreviewed`. Review a sample, especially failed items, before treating
a score as ground truth. A wrong reference answer shows up as a judge rationale that contradicts the passage.

## What is measured

Per item:

| Field | Meaning |
|---|---|
| `retrieval.{dense,lexical,hybrid}.evidence_rank` | rank (1–20) of the first chunk containing the evidence quote, or the source chunk itself; `null` = not in top 20 |
| `retrieval.*.document_rank` | rank of the first chunk from the source document |
| `status` | `answered`, `insufficient_evidence`, `needs_clarification`, or `error` (infrastructure; never counted as abstention) |
| `cites_source_document` / `cites_evidence` | the answer cites the source document / a chunk containing the evidence |
| `numeric_facts_present` | every number in the key facts appears in the answer (language-independent) |
| `armenian_answer` | at least 60% of the answer's letters are Armenian |
| `judge.correctness` | `correct` / `partially_correct` / `incorrect`, judged against the source passage |
| `judge.faithfulness` | whether the claims are supported by the excerpts the system cited |
| `outcome`, `score` | correct 1, partial 0.5, incorrect 0, false abstention 0; out-of-scope: abstained 1, answered 0 |
| `failure_stage` | `retrieval` if the evidence was not in the hybrid top 10, otherwise `generation` |

Summary: `accuracy` (mean score over answerable items), `strict_accuracy` (share fully correct),
`answered_rate`, `false_abstention_rate`, `correct_abstention_rate`, `faithful_rate`, citation rates,
retrieval recall@1/5/10/20 and MRR per variant, latency p50/p95, generator tokens and estimated USD cost
(OpenRouter list prices). It is broken down by language, category, knowledge base, split and document.

## Caveats

- The dataset reflects what the author model found testable. In the FSM corpus about 70% of the items are
  numbers, because the corpus is dominated by monthly and quarterly statistics.
- Near-duplicate documents (for example `Law on FSM.pdf` and `Law on FSM (1).pdf`) lower `document_rank`
  and `cites_source_document` even when the answer is right. `evidence_rank` and the judge are not affected,
  because they check content rather than document identity.
- The judge is an LLM. It is strict and usually explains its verdict, but it can be wrong. Treat
  differences of a few points between runs as noise unless they are consistent across categories.
- The evaluator calls the RAG engine directly, without HTTP, the generation semaphore or chat history.
  Latency therefore excludes queueing, and follow-up questions are not covered.

## Results

See [improvements.md](improvements.md#1-measured-baseline) for the baseline measured on 2026-12-06 and the
generator comparison.
