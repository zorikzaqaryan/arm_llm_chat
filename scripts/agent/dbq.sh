#!/bin/sh
# Named read-only PostgreSQL queries with compact output, so agents do not have to explore the schema.
# Usage: ./scripts/agent/dbq.sh <name> [arg]      (no name: list queries)
#   docs [kb-title]   documents with status, pages, chunks
#   doc <title-part>  versions, pages by method and jobs of matching documents
#   review            versions waiting for OCR review
#   jobs              job counts by type/status and the slowest ingest jobs
#   chat [n]          last n chat runs: status, model, prompt tokens, total ms (default 10)
#   timings           p50/p95 of each chat stage over the last 7 days
#   tables            on-disk size of the largest tables (exact counts: sql "select count(*) ...")
#   sql "<select>"    any read-only statement (wrapped in a read-only transaction)
set -eu
cd "$(dirname "$0")/../.."

psql_ro() {
  docker compose exec -T postgres psql -q -U postgres -d armchat -P pager=off -v ON_ERROR_STOP=1 \
    -c "SET default_transaction_read_only = on;" -c "$1"
}

name="${1:-}"
arg="${2:-}"
case "$name" in
  docs)
    psql_ro "select k.title kb, d.display_name doc, v.index_status, v.page_count pages,
      (select count(*) from chunks c where c.version_id = d.current_version_id) chunks
      from documents d join knowledge_bases k on k.id = d.knowledge_base_id
      left join document_versions v on v.id = d.latest_version_id
      where d.deleted_at is null and ('$arg' = '' or k.title = '$arg') order by 1, 2;" ;;
  doc)
    psql_ro "select d.display_name, v.version_number ver, v.index_status, v.extraction_status, v.page_count,
      (select string_agg(method || '=' || n, ' ') from (select method, count(*) n from document_pages p
         where p.version_id = v.id group by 1) m) pages_by_method,
      (select string_agg(type || ':' || status, ' ') from jobs j where j.version_id = v.id) jobs
      from documents d join document_versions v on v.document_id = d.id
      where d.display_name ilike '%' || '$arg' || '%' order by 1, 2;" ;;
  review)
    psql_ro "select d.display_name, v.page_count, (select count(*) from document_pages p
      where p.version_id = v.id and p.needs_review) pages_to_review, v.created_at::date
      from document_versions v join documents d on d.id = v.document_id
      where v.needs_review and v.index_status <> 'published' and d.deleted_at is null;" ;;
  jobs)
    psql_ro "select type, status, count(*), round(avg(extract(epoch from finished_at - started_at))) avg_s
      from jobs group by 1, 2 order by 1, 2;"
    psql_ro "select d.display_name, v.page_count, extract(epoch from j.finished_at - j.started_at)::int secs
      from jobs j join document_versions v on v.id = j.version_id join documents d on d.id = v.document_id
      where j.type = 'ingest_version' and j.finished_at is not null order by secs desc limit 5;" ;;
  chat)
    psql_ro "select created_at::timestamp(0), status, settings->>'llm_model' model,
      details->'diagnostics'->'usage'->>'prompt_tokens' prompt_tok, details->'timings'->>'total_ms' total_ms, error_code
      from chat_runs order by created_at desc limit ${arg:-10};" ;;
  timings)
    psql_ro "select s->>'stage' stage, count(*) n,
      percentile_cont(0.5) within group (order by (s->>'ms')::float)::int p50_ms,
      percentile_cont(0.95) within group (order by (s->>'ms')::float)::int p95_ms
      from chat_runs r, jsonb_array_elements(r.details->'timings'->'stages') s
      where r.created_at > now() - interval '7 days' group by 1 order by p50_ms desc;" ;;
  tables)
    psql_ro "select relname tbl, pg_size_pretty(pg_total_relation_size(relid)) size_incl_indexes
      from pg_stat_user_tables order by pg_total_relation_size(relid) desc limit 12;" ;;
  sql)
    psql_ro "$arg" ;;
  *)
    sed -n '3,11p' "$0" | sed 's/^# \{0,1\}//' ;;
esac
