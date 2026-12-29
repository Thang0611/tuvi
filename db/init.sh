#!/usr/bin/env bash
# The PostgreSQL entrypoint sources non-executable scripts.
(
    set +x
    set -eu
    directory=${TUVI_SECRETS_DIR:-/run/secrets}
    bootstrap=${TUVI_BOOTSTRAP_SQL:-/opt/tuvi/bootstrap.sql}
    for role in migrator api worker backup; do
        file="$directory/$role"
        value=$(cat "$file")
        size=$(wc -c < "$file")
        if [[ ! $value =~ ^[0-9a-fA-F]{64}$ || $size -gt 65 ]] ||
           [[ $size -eq 65 && $(tail -c 1 "$file" | wc -l) -ne 1 ]]; then
            echo "Invalid secret for $role" >&2
            exit 1
        fi
        export "TUVI_PASSWORD_$role=$value"
    done
    psql -X -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-tuvi}" \
        -f "$bootstrap" -f - <<'SQL'
\getenv migrator TUVI_PASSWORD_migrator
\getenv api TUVI_PASSWORD_api
\getenv worker TUVI_PASSWORD_worker
\getenv backup TUVI_PASSWORD_backup
BEGIN;
SET LOCAL log_statement = 'none';
SET LOCAL log_min_duration_statement = -1;
SET LOCAL log_min_error_statement = 'panic';
SET LOCAL password_encryption = 'scram-sha-256';
ALTER ROLE tuvi_migrator PASSWORD :'migrator';
ALTER ROLE tuvi_api PASSWORD :'api';
ALTER ROLE tuvi_worker PASSWORD :'worker';
ALTER ROLE tuvi_backup PASSWORD :'backup';
COMMIT;
SQL
)
