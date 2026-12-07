#!/bin/sh
# Index all PDF/DOCX files under a folder (default: ./pdf_examples). Each subfolder becomes a knowledge
# base with the folder's name; files in the root go to "Օրենքներ". Re-running only adds new/changed files.
# The ingest worker is started if it is not running; set STOP_WORKER_AFTER=1 to stop it again when the
# import has finished (jobs are durable: later UI uploads wait as "queued" until the worker runs).
# Usage: [STOP_WORKER_AFTER=1] ./scripts/ingest-folder.sh [folder] [manager-username]
set -eu
cd "$(dirname "$0")/.."
DIR="$(cd "${1:-pdf_examples}" && pwd)"
USER_NAME="${2:-manager}"
COMPOSE="docker compose -f compose.yaml"
if [ -f .cache/ollama-native.pid ] || launchctl print "gui/$(id -u)/com.armchat.ollama" >/dev/null 2>&1; then
  COMPOSE="docker compose -f compose.yaml -f compose.mac-external.yaml"
fi
$COMPOSE up -d --no-recreate worker dispatcher
status=0
$COMPOSE run --rm -v "$DIR:/in:ro" api python -m api.cli bulk-ingest --username "$USER_NAME" --dir /in --wait || status=$?
if [ "${STOP_WORKER_AFTER:-0}" = "1" ]; then
  $COMPOSE stop worker
fi
exit "$status"
