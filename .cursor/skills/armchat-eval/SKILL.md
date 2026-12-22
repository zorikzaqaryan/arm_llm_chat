---
name: armchat-eval
description: Measures answer accuracy, retrieval recall and latency of the Armenian document chat with the Q&A harness on OpenRouter, compares generator models, and reads results cheaply. Use when the user asks how accurate the chat is, to test a change, compare models, regenerate test questions, or check evaluation results.
---

# Evaluate the chat

## Read existing results first (cheap)

```bash
cat evaluation/results/INDEX.md                    # one line per report
jq '.summary.overall' evaluation/results/<report>.json
sed -n '1,60p' evaluation/results/<report>.md      # headline, outcomes, retrieval tables
```

Never read report `.json` files whole (0.2–1.6 MB).

## Run

All commands run in the api container; prefix long runs with `caffeinate -i -s` on macOS.

| Goal | Command | Time / cost |
|---|---|---|
| Quick check after a change | `./scripts/eval-qa.sh evaluate --dataset evaluation/datasets/generated/qa_fsm_laws_v1.jsonl --split heldout --language hy --out evaluation/results/local/check.json` | ~2 min, <$0.10 |
| Full baseline | same without `--split/--language`, `--concurrency 6` | ~10 min, ~$0.40 |
| Compare a generator (OpenRouter) | add `--generator-model qwen/<model>` (Qwen3.5 family only) | as above |
| Compare a local Ollama generator | `EVAL_LOCAL_GENERATOR=1` + Mac Ollama model (skill `armchat-local-generator`) | slower; concurrency 1 |
| Retrieval only | `./scripts/eval-qa.sh sweep --dataset ... --out evaluation/results/local/sweep.json` | ~3 min, $0 (`--with-trigram`: ~20 min) |
| Keyword encoder configs | `./scripts/eval-qa.sh tune-sparse --dataset ... --out ... --config '{"b": 0.3}'` | ~2.5 min, $0 |
| New dataset after corpus changes | `./scripts/eval-qa.sh generate --out evaluation/datasets/generated/qa_<name>.jsonl --per-doc 2 --languages hy,en` | ~3 min, ~$0.10 |
| Retry failed rows | rerun the same command with `--resume` | |

## Interpret

- Headline: `accuracy` (correct 1, partial 0.5), `strict_accuracy`, `faithful_rate`, hybrid `recall@10`, latency p50.
- `failure_stage`: `retrieval` (evidence not in hybrid top 10) or `generation`.
- `generator_tokens.provider_to_local_ratio_p50` should be ~1.0 (Qwen3.5 tokenizer budget is exact).
- Differences under ~5 points on 75 items are noise. Bursts of `inference_unavailable` usually mean the host
  slept; use `--resume`.

## Keep results

```bash
cp evaluation/results/local/<name>.{json,md} evaluation/results/ && python3 scripts/agent/results_index.py
```

Update `docs/improvements.md` section 0 when a change ships. Details: `docs/evaluation.md`.
