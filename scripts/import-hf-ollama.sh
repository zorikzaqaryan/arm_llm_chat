#!/bin/sh
# Import a Hugging Face Qwen3.5-family model into native Ollama for Mac mode.
#
# Usage:
#   ./scripts/import-hf-ollama.sh Metric-AI/Ayb-0.5-9B ayb-0.5-9b
#   ./scripts/import-hf-ollama.sh Metric-AI/Ayb-0.5-9B ayb-0.5-9b int8   # higher quality, more RAM
#   ./scripts/import-hf-ollama.sh Metric-AI/Ayb-0.5-9B ayb-0.5-9b ''     # keep bf16/fp16 (largest)
#
# Quantize values (Ollama ≥0.40 safetensors import): int4 | int8 | nvfp4 | mxfp4 | mxfp8
#
# Prerequisites:
#   - Native Ollama running on 127.0.0.1:11434 (./scripts/up-mac.sh starts it)
#   - HF access for gated repos: `.venv/bin/hf auth login` (read token)
#   - Architecture must be Qwen3.5-family while LLM_TOKENIZER_REPO=Qwen/Qwen3.5-9B
#
# Then point the chat at it (Mac mode):
#   LLM_PROVIDER=ollama LLM_MODEL_BASE=ayb-0.5-9b LLM_MODEL=armenian-chat-v1
#   docker compose -f compose.yaml -f compose.mac-external.yaml run --rm model-init
#   ./scripts/up-mac.sh
set -eu
cd "$(dirname "$0")/.."

REPO="${1:?Hugging Face repo id, e.g. Metric-AI/Ayb-0.5-9B}"
TAG="${2:?Ollama model tag, e.g. ayb-0.5-9b}"
QUANT="${3-int4}"
OLLAMA_URL="${OLLAMA_URL:-http://127.0.0.1:11434}"
DIR=".cache/hf-ollama/$(echo "$REPO" | tr '/' '_')"
HF="${PWD}/.venv/bin/hf"

if [ ! -x "$HF" ]; then
  echo "missing $HF; create the venv first" >&2
  exit 1
fi
if ! curl -fsS "$OLLAMA_URL/api/version" >/dev/null; then
  echo "Ollama is not reachable at $OLLAMA_URL; start it with ./scripts/up-mac.sh" >&2
  exit 1
fi

mkdir -p "$DIR"
echo "downloading $REPO → $DIR (large; resumes if interrupted) ..."
"$HF" download "$REPO" \
  --local-dir "$DIR" \
  --include "*.safetensors" "*.json" "*.jinja" "tokenizer*" "LICENSE*" "NOTICE*" "Qwen-LICENSE"

ARCH="$(python3 -c "import json; print(json.load(open('$DIR/config.json')).get('model_type',''))")"
case "$ARCH" in
  qwen3_5|qwen3.5|qwen3) ;;
  *)
    echo "refusing: model_type='$ARCH' is not Qwen3.5-family (prompt budgets use Qwen/Qwen3.5-9B)" >&2
    exit 1
    ;;
esac

MODELFILE="$DIR/Modelfile.armchat"
{
  echo "FROM $PWD/$DIR"
  echo "PARAMETER temperature 0"
  echo "PARAMETER num_ctx ${LLM_CONTEXT_TOKENS:-8192}"
} >"$MODELFILE"

if [ -n "$QUANT" ]; then
  echo "creating Ollama model $TAG from safetensors (quantize=$QUANT) ..."
  OLLAMA_HOST="$OLLAMA_URL" ollama create "$TAG" -f "$MODELFILE" -q "$QUANT"
else
  echo "creating Ollama model $TAG from safetensors (no extra quantize) ..."
  OLLAMA_HOST="$OLLAMA_URL" ollama create "$TAG" -f "$MODELFILE"
fi
OLLAMA_HOST="$OLLAMA_URL" ollama show "$TAG" | head -40
echo "ok: ollama model '$TAG' ready. Set LLM_MODEL_BASE=$TAG and run model-init / up-mac.sh."
