#!/bin/sh
# Apple Silicon only: run the embedding service natively on the Mac GPU and route the stack to it.
#   ./scripts/embed-host.sh start    install once into .cache/, start on 127.0.0.1:8001, switch the stack over
#   ./scripts/embed-host.sh stop     switch back to the Docker service and stop the native one
# Same code, model revision and vectors as the container; only the speed differs. See compose.embed-host.yaml.
set -eu
cd "$(dirname "$0")/.."
VENV=.cache/embed-venv; HF="$PWD/.cache/embed-hf"; PIDFILE=.cache/embed-host.pid
MODEL=models--Metric-AI--armenian-text-embeddings-2-large

ready() { curl -s --noproxy '*' -m 5 http://127.0.0.1:8001/health/ready | grep -q '"status":"ok"'; }

install() {
  [ "$(uname -sm)" = "Darwin arm64" ] || { echo "needs an Apple Silicon Mac" >&2; exit 2; }
  if [ ! -d "$HF/hub/$MODEL/snapshots" ]; then
    echo "copying the pinned model from the Docker volume (2.1 GB)"
    mkdir -p "$HF/hub/$MODEL"
    docker compose run --rm --no-deps -T embedding tar -C "/models/hf/hub/$MODEL" -chf - snapshots |
      tar -xf - -C "$HF/hub/$MODEL"
  fi
  if ! "$VENV/bin/python" -c 'import torch, sentence_transformers' 2>/dev/null; then
    echo "installing torch for macOS into $VENV"
    UV_PROJECT_ENVIRONMENT="$VENV" uv sync -q --frozen --no-dev --extra embedding --no-install-project \
      --python "$(readlink -f .venv/bin/python)"
    # Same versions as uv.lock, which pins these three for Linux only.
    uv pip install -q --python "$VENV/bin/python" 'torch==2.15.0' 'sentence-transformers==6.3.0' 'transformers==5.25.0'
  fi
}

case "${1:-}" in
  start)
    install
    if ! ready; then
      HF_HOME="$HF" HF_HUB_OFFLINE=1 EMBEDDING_DEVICE=mps PYTHONPATH=apps:packages \
        nohup "$VENV/bin/uvicorn" embedding.main:app --host 127.0.0.1 --port 8001 --no-access-log \
        > .cache/embed-host.log 2>&1 &
      echo $! > "$PIDFILE"
      n=0; until ready; do n=$((n + 1)); [ $n -lt 60 ] || { tail -5 .cache/embed-host.log >&2; exit 1; }; sleep 2; done
    fi
    docker compose -f compose.yaml -f compose.embed-host.yaml up -d --no-deps embedding
    echo "embeddings run on the Mac GPU" ;;
  stop)
    docker compose -f compose.yaml up -d --no-deps embedding
    if [ -f "$PIDFILE" ]; then kill "$(cat "$PIDFILE")" 2>/dev/null || true; rm -f "$PIDFILE"; fi
    echo "embeddings run in Docker again" ;;
  *) echo "usage: $0 start|stop" >&2; exit 2 ;;
esac
