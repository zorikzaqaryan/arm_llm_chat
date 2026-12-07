#!/bin/sh
# Stop the application containers and native Ollama (LaunchAgent). Data volumes and models are kept.
# Pass --keep-ollama to leave native Ollama running.
set -eu
cd "$(dirname "$0")/.."
docker compose -f compose.yaml -f compose.mac-external.yaml stop
if [ "${1:-}" != "--keep-ollama" ]; then
  launchctl bootout "gui/$(id -u)/com.armchat.ollama" 2>/dev/null && echo "native Ollama stopped" || true
fi
