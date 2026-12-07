#!/bin/sh
# Start the stack with the chat model on OpenRouter (see compose.openrouter.yaml).
set -eu
cd "$(dirname "$0")/.."

COMPOSE="docker compose -f compose.yaml -f compose.openrouter.yaml"

if ! grep -qE '^OPENROUTER_API_KEY=.+' .env 2>/dev/null; then
  echo "OPENROUTER_API_KEY is not set in .env" >&2
  exit 1
fi

docker compose stop ollama >/dev/null 2>&1 || true
$COMPOSE up -d postgres redis qdrant
$COMPOSE up -d --build --force-recreate api
$COMPOSE up -d worker worker-maintenance dispatcher embedding ui

i=0
until $COMPOSE exec -T api python -c "import json,urllib.request,sys; d=json.load(urllib.request.urlopen('http://127.0.0.1:8000/health/ready')); sys.exit(0 if d['checks'].get('chat')=='ok' else 1)" 2>/dev/null; do
  i=$((i + 1))
  if [ "$i" -gt 60 ]; then
    echo "API is up but chat is not ready; check: $COMPOSE logs api" >&2
    exit 1
  fi
  sleep 2
done
echo "ready: chat uses OpenRouter ($(grep -E '^OPENROUTER_MODEL=' .env | cut -d= -f2 || true)). Open http://127.0.0.1:8501"
