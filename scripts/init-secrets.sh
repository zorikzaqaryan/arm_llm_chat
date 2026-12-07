#!/bin/sh
# Generate random local secrets once (never committed; ./secrets is git-ignored).
# The directory is 0700 (host protection); files are 0644 because Compose file secrets are
# bind-mounted with host permissions and must be readable by the non-root container user.
set -eu
mkdir -p secrets
chmod 700 secrets
for name in postgres_superuser_password postgres_app_password postgres_migration_password; do
  file="secrets/${name}.txt"
  if [ ! -s "$file" ]; then
    python3 -c 'import secrets; print(secrets.token_urlsafe(32))' > "$file"
    echo "created $file"
  else
    echo "kept existing $file"
  fi
  chmod 644 "$file"
done
