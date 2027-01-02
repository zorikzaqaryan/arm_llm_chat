---
name: armchat-eval
description: Measures answer accuracy, retrieval recall and latency of the Armenian document chat with the Q&A harness on OpenRouter, compares generator models, and reads results cheaply. Use when the user asks how accurate the chat is, to test a change, compare models, regenerate test questions, or check evaluation results.
---

# Evaluate the chat

## Read existing results first (cheap)

```bash
cat evaluation/results/INDEX.md                    # one line per report
jq '.summary.answers' evaluation/results/<report>.json   # kit reports; archived QA uses .summary.overall
sed -n '1,60p' evaluation/results/<report>.md      # headline, outcomes, retrieval tables
```

Never read report `.json` files whole (0.2–1.6 MB).

## Run the FSM kit (current corpus; use this by default)

Datasets `evaluation/datasets/fsm_kit_v1/{scenarios,fresh_client,lookup_sample,lookup}.jsonl`. Commands: `docs/evaluation.md`, first section. Official runs read `MANIFEST.json` and execute preflight.

| Goal | Mode | Time / cost |
|---|---|---|
| Search change | `kit --mode retrieval` on lookup / `tune_lookup`, `kit-fusion` | under 1 min on 72 scenarios, $0 |
| Generator only | `kit --mode oracle --generator-model qwen/<m>` | 64 questions, $0.02–0.40 + judge ~$0.05 |
| Real chat | `EVAL_LOCAL_GENERATOR=1 kit --mode e2e --dataset scenarios.jsonl --concurrency 1` | local `qwen3.6:27b`; do not switch back to Ayb |
| Compare models | `python -m evaluation.kit_compare` | trust only differences with p < 0.05 |

Answer quality: `scenarios` + `fresh_client` (Armenian letters). Lookup is a search diagnostic; if a lookup e2e run is paid, label it extractive lookup and never average it with scenarios. Report scenarios and lookup separately, and critical errors next to the score. Check `errors` before comparing:
`http_402` means the OpenRouter credit is short; add credit, then `--resume`. Try any new judge on 5 answers first.

## Run the earlier tools (their old datasets refer to removed documents)

All commands run in the api container; prefix long runs with `caffeinate -i -s` on macOS.

| Goal | Command | Time / cost |
|---|---|---|
| Quick check after a change | `EVAL_LOCAL_GENERATOR=1 ./scripts/eval-qa.sh kit --mode retrieval --dataset evaluation/datasets/fsm_kit_v1/lookup_sample.jsonl --out evaluation/results/local/check.json` | a few minutes, $0 |
| Full baseline | `EVAL_LOCAL_GENERATOR=1 ./scripts/eval-qa.sh kit --mode e2e --dataset evaluation/datasets/fsm_kit_v1/scenarios.jsonl --concurrency 1 --out evaluation/results/local/e2e_scenarios_hy.json` | local `qwen3.6:27b`, concurrency 1 |
| Compare a generator (OpenRouter) | add `--generator-model qwen/<model>` (Qwen3.5 family only) | as above |
| Compare a local Ollama generator | `EVAL_LOCAL_GENERATOR=1` + Mac Ollama model (skill `armchat-local-generator`) | slower; concurrency 1 |
| Retrieval only | `./scripts/eval-qa.sh sweep --dataset ... --out evaluation/results/local/sweep.json` | ~3 min, $0 (`--with-trigram`: ~20 min) |
| Keyword encoder configs | `./scripts/eval-qa.sh tune-sparse --dataset ... --out ... --config '{"b": 0.3}'` | ~2.5 min, $0 |
| New dataset after corpus changes | `./scripts/eval-qa.sh generate --out evaluation/datasets/generated/qa_<name>.jsonl --per-doc 2 --languages hy,en` | ~3 min, ~$0.10 |
| Retry failed rows | rerun the same command with `--resume` | |

## Interpret

- Headline kit score: full 1, partial 0.5, wrong or critical 0. Report `critical_errors` next to the score.
  Archived generated-QA reports still use `accuracy`, `strict_accuracy`, `faithful_rate`.
- `failure_stage`: `retrieval` (evidence not in hybrid top 10) or `generation`.
- `generator_tokens.provider_to_local_ratio_p50` should be ~1.0 (Qwen3.5 tokenizer budget is exact).
- Differences under ~5 points on 75 items are noise. Bursts of `inference_unavailable` usually mean the host
  slept; use `--resume`.

## Keep results

Kit reports: copy only the `.json`, as `evaluation/results/kit_<name>.json`, never the `.rows.jsonl`.

```bash
cp evaluation/results/local/<name>.{json,md} evaluation/results/ && python3 scripts/agent/results_index.py
```

Update `docs/improvements.md` section 0 when a change ships. Details: `docs/evaluation.md`.
