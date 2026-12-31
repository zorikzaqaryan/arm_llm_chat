#!/bin/sh
# Replace the whole document corpus: back up, delete old documents, import a folder, verify.
# Works in every generator mode: existing containers are stopped and started, never recreated.
#
# Usage: ./scripts/reimport-docs.sh [options] [folder]        (default folder: pdf_examples/FSM-docs)
#   --dry-run       show what would be deleted and imported, change nothing
#   --yes           do not ask for confirmation
#   --import-only   keep existing documents; add only new files (no backup, no reset)
#   --with-chats    also delete chat history (kept by default)
#   --no-backup     skip the backup of PostgreSQL and stored files
#   --gpu           Apple Silicon: embed on the Mac GPU during the import (~27x faster), then switch back
#   --workers N     ingest worker processes during the import (default 2; each needs up to 6 GB and 4 CPUs)
#   --user NAME     manager account that owns the documents (default: manager)
#
# Each top-level subfolder becomes a knowledge base, all nested folders are included. The import resumes
# after an interruption with --import-only. The last step prints a verification report (exit 1 if a file is
# missing or failed, or if PostgreSQL and Qdrant disagree).
set -eu
cd "$(dirname "$0")/.."

DRY=0; YES=0; RESET=1; BACKUP=1; CHATS=""; WORKERS=2; USER_NAME=manager; GPU=0; DIR=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --yes) YES=1 ;;
    --import-only) RESET=0; BACKUP=0 ;;
    --with-chats) CHATS="--with-chats" ;;
    --no-backup) BACKUP=0 ;;
    --gpu) GPU=1 ;;
    --workers) WORKERS="$2"; shift ;;
    --user) USER_NAME="$2"; shift ;;
    -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) DIR="$1" ;;
  esac
  shift
done
DIR="${DIR:-pdf_examples/FSM-docs}"
[ -d "$DIR" ] || { echo "folder not found: $DIR" >&2; exit 2; }
DIR="$(cd "$DIR" && pwd)"

COMPOSE="docker compose -f compose.yaml"
cli() { $COMPOSE run --rm --no-deps -T "$@"; }
count() { find "$DIR" -type f -not -path '*/.*' \( -iname '*.pdf' -o -iname '*.docx' \) | wc -l | tr -d ' '; }

FILES="$(count)"
[ "$FILES" -gt 0 ] || { echo "no PDF or DOCX files in $DIR" >&2; exit 2; }
echo "== folder: $DIR ($FILES files)"
if [ "$RESET" = 1 ]; then
  echo "== current corpus (will be deleted)"
  cli api python -m api.cli reset-corpus $CHATS 2>/dev/null || [ $? -eq 2 ]
fi
[ "$DRY" = 0 ] || { echo "dry run: nothing changed"; exit 0; }

if [ "$RESET" = 1 ] && [ "$YES" = 0 ]; then
  printf 'Delete the current corpus and import %s files? Type "yes": ' "$FILES"
  read -r answer
  [ "$answer" = "yes" ] || { echo "cancelled"; exit 1; }
fi

if [ "$BACKUP" = 1 ]; then
  echo "== backup"
  cli ops backup
fi

if [ "$RESET" = 1 ]; then
  echo "== reset"
  $COMPOSE stop worker worker-maintenance dispatcher
  cli api python -m api.cli reset-corpus --confirm $CHATS
fi

echo "== import"
if [ "$GPU" = 1 ]; then
  trap './scripts/embed-host.sh stop' EXIT
  ./scripts/embed-host.sh start
fi
$COMPOSE up -d --no-deps --no-recreate --scale worker="$WORKERS" worker
$COMPOSE up -d --no-deps --no-recreate worker-maintenance dispatcher
ARCHIVE=""; [ "$RESET" = 0 ] || ARCHIVE="--archive-empty-kbs"
status=0
cli -v "$DIR:/in:ro" api python -m api.cli bulk-ingest --username "$USER_NAME" --dir /in --wait $ARCHIVE || status=$?
$COMPOSE up -d --no-deps --no-recreate --scale worker=1 worker

echo "== verify"
cli -v "$DIR:/in:ro" api python -m api.cli verify-corpus --dir /in || status=$?
exit "$status"
