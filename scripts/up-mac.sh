#!/bin/sh
# Start the stack in Mac mode: native Ollama on the host (Apple GPU), everything else in Docker.
# 1. ensure native Ollama runs on 127.0.0.1:11434 as a per-user LaunchAgent (local-only, no cloud;
#    launchd keeps it alive and starts it at login)
# 2. wait until it answers; ensure the generator model exists (runs model-init if missing)
# 3. stop the bundled Ollama container and start the application services with the Mac override
set -eu
cd "$(dirname "$0")/.."

OLLAMA_URL="http://127.0.0.1:11434"
MODEL="$(grep -E '^LLM_MODEL=' .env 2>/dev/null | cut -d= -f2)"
MODEL="${MODEL:-armenian-chat-v1}"
LABEL="com.armchat.ollama"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/armchat-ollama.log"
COMPOSE="docker compose -f compose.yaml -f compose.mac-external.yaml"

OLLAMA_BIN="$(command -v ollama || true)"
if [ -z "$OLLAMA_BIN" ]; then
  echo "Native Ollama is not installed. Install it with: brew install ollama" >&2
  exit 1
fi

if curl -fsS "$OLLAMA_URL/api/version" >/dev/null 2>&1; then
  echo "native Ollama already running: $(curl -fsS "$OLLAMA_URL/api/version")"
else
  echo "starting native Ollama via launchd ($PLIST) ..."
  mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
  cat >"$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>$OLLAMA_BIN</string><string>serve</string></array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>OLLAMA_HOST</key><string>127.0.0.1:11434</string>
    <key>OLLAMA_NO_CLOUD</key><string>1</string>
    <key>OLLAMA_KEEP_ALIVE</key><string>30m</string>
    <key>OLLAMA_FLASH_ATTENTION</key><string>1</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
EOF
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$PLIST"
fi

i=0
until curl -fsS "$OLLAMA_URL/api/version" >/dev/null 2>&1; do
  i=$((i + 1))
  if [ "$i" -gt 60 ]; then
    echo "native Ollama did not become ready; see $LOG" >&2
    exit 1
  fi
  sleep 1
done
echo "native Ollama ready"

$COMPOSE up -d postgres redis qdrant
docker compose stop ollama >/dev/null 2>&1 || true

if ! ollama list | awk 'NR>1 {print $1}' | grep -qx -e "$MODEL" -e "$MODEL:latest"; then
  echo "model $MODEL missing in native Ollama: running model-init (downloads the base model once) ..."
  $COMPOSE run --rm model-init
fi

$COMPOSE up -d api worker worker-maintenance dispatcher embedding ui

i=0
until $COMPOSE exec -T api python -c "import json,urllib.request,sys; d=json.load(urllib.request.urlopen('http://127.0.0.1:8000/health/ready')); sys.exit(0 if d['checks'].get('chat')=='ok' else 1)" 2>/dev/null; do
  i=$((i + 1))
  if [ "$i" -gt 60 ]; then
    echo "API is up but chat is not ready; check: $COMPOSE logs api" >&2
    exit 1
  fi
  sleep 2
done
echo "ready: chat uses native Ollama. Open http://127.0.0.1:8501"
