#!/bin/sh
# Q&A accuracy harness against the running stack.
# Main benchmark (FSM kit; modes retrieval | oracle | e2e). Answer quality: scenarios + fresh_client.
# Lookup is a search diagnostic. Local generator:
#   EVAL_LOCAL_GENERATOR=1 ./scripts/eval-qa.sh kit --dataset evaluation/datasets/fsm_kit_v1/scenarios.jsonl \
#       --mode e2e --concurrency 1 --out evaluation/results/local/e2e_scenarios_hy.json [--resume]
# Self-generated questions and older tools:
# Default: OpenRouter generator + OpenRouter judge (compose.openrouter.yaml).
# Local Mac Ollama generator (judge still on OpenRouter):
#   EVAL_LOCAL_GENERATOR=1 ./scripts/eval-qa.sh evaluate ...
#   ./scripts/eval-qa.sh generate --out evaluation/datasets/generated/qa_v1.jsonl [--per-doc 2]
# Official kit runs execute manifest preflight. Use --diagnostic only for non-official checks.
#   ./scripts/eval-qa.sh evaluate --dataset evaluation/datasets/generated/qa_v1.jsonl \
#       --out evaluation/results/local/qa_v1.json [--limit 20] [--resume]
#   ./scripts/eval-qa.sh sweep --dataset evaluation/datasets/generated/qa_v1.jsonl \
#       --out evaluation/results/local/retrieval_sweep.json      (retrieval only, no LLM calls)
#   ./scripts/eval-qa.sh tune-sparse --dataset ... --out ... --config '{"prefix_lens": [5, 7]}'  (keyword encoder)
# Paths are relative to the repository root. The local ./evaluation folder is mounted over the installed
# package, so edits take effect without rebuilding the image. Set EVAL_USERNAME (default: manager) and
# optionally EVAL_AUTHOR_MODEL / EVAL_JUDGE_MODEL in .env.
set -eu
cd "$(dirname "$0")/.."

cmd="${1:-}"
case "$cmd" in
  generate) module=evaluation.qa_generate ;;
  evaluate) module=evaluation.qa_evaluate ;;
  sweep) module=evaluation.retrieval_sweep ;;
  tune-sparse) module=evaluation.sparse_tuning ;;
  kit) module=evaluation.kit_evaluate ;;
  kit-fusion) module=evaluation.kit_fusion ;;
  kit-fresh) module=evaluation.kit_fresh ;;
  kit-ablation) module=evaluation.kit_ablation ;;
  kit-validate) module=evaluation.kit_validate ;;
  kit-manifest) module=evaluation.kit_manifest ;;
  *) echo "usage: $0 kit|kit-validate|kit-manifest|kit-fusion|kit-fresh|kit-ablation|generate|evaluate|sweep|tune-sparse [options]  (see --help of each)" >&2; exit 2 ;;
esac
shift

if ! grep -qE '^OPENROUTER_API_KEY=.+' .env 2>/dev/null; then
  echo "OPENROUTER_API_KEY is not set in .env" >&2
  exit 1
fi
mkdir -p evaluation/datasets/generated evaluation/results/local

if [ "${EVAL_AYB_MLX:-}" = "1" ]; then
  # Host MLX OpenAI server for Ayb (Mac stand-in for vLLM); OpenRouter judge. See compose.ayb-mlx.yaml.
  COMPOSE="docker compose -f compose.yaml -f compose.mac-external.yaml -f compose.ayb-mlx.yaml"
elif [ "${EVAL_LOCAL_GENERATOR:-}" = "1" ]; then
  # Native Ollama on the host for answers; OpenRouter only for the judge/author.
  COMPOSE="docker compose -f compose.yaml -f compose.mac-external.yaml -f compose.eval-local.yaml"
else
  COMPOSE="docker compose -f compose.yaml -f compose.openrouter.yaml"
fi

# EVAL_LIVE_CODE=1: measure the working tree (packages/ and prompts/) without rebuilding the image.
live="-e PYTHONPATH=/app"
if [ "${EVAL_LIVE_CODE:-}" = "1" ]; then
  live="-v ./packages:/app/packages:ro -v ./prompts:/app/prompts:ro -e PYTHONPATH=/app/packages:/app"
fi

# EVAL_SET="A=1 B=2": override application settings for one run (ablations).
for pair in ${EVAL_SET:-}; do live="$live -e $pair"; done

# shellcheck disable=SC2086
exec $COMPOSE run --rm -T \
  -v "$PWD/evaluation:/app/evaluation" \
  $live \
  api python -m "$module" --username "${EVAL_USERNAME:-manager}" "$@"
