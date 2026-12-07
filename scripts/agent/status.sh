#!/bin/sh
# One-call stack summary for agents and operators (read-only, ~25 lines of output):
# containers, generator mode/model, readiness checks, corpus counts, job queue, last reconcile.
# Usage: ./scripts/agent/status.sh
set -u
cd "$(dirname "$0")/../.."

echo "== containers (service status)"
docker compose ps -a --format '{{.Service}} {{.Status}}' 2>/dev/null | sed 's/ (healthy)/ ok/' || echo "docker compose unavailable"

echo "== generator"
docker compose exec -T api sh -c 'echo "provider=$LLM_PROVIDER model=$LLM_MODEL context=$LLM_CONTEXT_TOKENS"' 2>/dev/null \
  || echo "api not running"

echo "== readiness"
docker compose exec -T api python -c "import json,urllib.request;d=json.load(urllib.request.urlopen('http://127.0.0.1:8000/health/ready',timeout=10));print(d['status'], ' '.join(f'{k}={v}' for k,v in d['checks'].items()))" 2>/dev/null \
  || echo "readiness unavailable"

echo "== corpus / jobs / chat"
docker compose exec -T postgres psql -U postgres -d armchat -At -F ' ' -c "
select 'kbs', string_agg(title || ':' || status, ', ') from knowledge_bases;
select 'documents', count(*) filter (where deleted_at is null), 'published', count(*) filter (where current_version_id is not null and deleted_at is null) from documents;
select 'versions_needing_review', count(*) from document_versions where needs_review and index_status <> 'published';
select 'chunks', count(*) from chunks c join documents d on d.current_version_id = c.version_id;
select 'jobs_active', coalesce(string_agg(type || ':' || status || '=' || n, ', '), 'none') from (select type, status, count(*) n from jobs where status in ('pending','queued','running') group by 1,2) s;
select 'last_reconcile', created_at::timestamp(0), payload->>'deep', status from jobs where type = 'reconcile' order by created_at desc limit 1;
select 'chat_runs_24h', coalesce(string_agg(status || '=' || n, ', '), 'none') from (select status, count(*) n from chat_runs where created_at > now() - interval '24 hours' group by 1) s;
" 2>/dev/null || echo "postgres unavailable"
