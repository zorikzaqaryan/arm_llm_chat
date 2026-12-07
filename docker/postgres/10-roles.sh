#!/bin/bash
# Runs once on first database initialization (docker-entrypoint-initdb.d).
# Creates a schema-owning migration role and a least-privileged runtime role.
set -euo pipefail

read_secret() {
  local file="$1"
  if [[ ! -s "$file" ]]; then
    echo "missing secret file: $file" >&2
    exit 1
  fi
  tr -d '\r\n' < "$file"
}

APP_PASSWORD="$(read_secret "${POSTGRES_APP_PASSWORD_FILE}")"
MIGRATION_PASSWORD="$(read_secret "${POSTGRES_MIGRATION_PASSWORD_FILE}")"
APP_USER="${POSTGRES_APP_USER:-armchat_app}"
MIGRATION_USER="${POSTGRES_MIGRATION_USER:-armchat_migrator}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v app_user="$APP_USER" -v app_password="$APP_PASSWORD" \
  -v mig_user="$MIGRATION_USER" -v mig_password="$MIGRATION_PASSWORD" \
  -v db="$POSTGRES_DB" <<'SQL'
-- CREATEDB lets the operator run `restore-verify` into a separate scratch database.
CREATE ROLE :"mig_user" LOGIN CREATEDB PASSWORD :'mig_password';
CREATE ROLE :"app_user" LOGIN PASSWORD :'app_password';
REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"db" TO :"mig_user", :"app_user";
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
ALTER SCHEMA public OWNER TO :"mig_user";
GRANT USAGE ON SCHEMA public TO :"app_user";
CREATE EXTENSION IF NOT EXISTS pg_trgm;
ALTER DEFAULT PRIVILEGES FOR ROLE :"mig_user" IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"app_user";
ALTER DEFAULT PRIVILEGES FOR ROLE :"mig_user" IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO :"app_user";
SQL
