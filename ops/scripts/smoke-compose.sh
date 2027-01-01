#!/usr/bin/env bash
# Explicit local run only. A passed run removes its own project and secrets. A failed one, or any
# run with TUVI_KEEP=1, keeps both for inspection.
set -euo pipefail
if [[ $# != 1 || $1 != --run ]]; then
    echo "Usage: bash ops/scripts/smoke-compose.sh --run" >&2
    exit 2
fi
cd "$(dirname "$0")/../.."
unset COMPOSE_FILE COMPOSE_PROJECT_NAME COMPOSE_PROFILES COMPOSE_ENV_FILES
# Refuse a remote daemon even if the caller selected another Docker context.
endpoint=${DOCKER_HOST:-$(docker context inspect --format '{{.Endpoints.docker.Host}}')}
[[ $endpoint == unix:///* ]] || { echo "Local Docker socket required" >&2; exit 1; }
unset DOCKER_CONTEXT
export DOCKER_HOST="$endpoint"
docker version --format '{{.Server.Version}}'
project="tuviqa$(python3 -c 'import secrets; print(secrets.token_hex(16))')"
work=$(mktemp -d "./.secrets-$project.XXXXXXXX")
work=$(cd "$work" && pwd)
export TUVI_SECRETS_DIR="$work/secrets"
printf 'Project %s, private directory %s\n' "$project" "$work"
python3 ops/scripts/init-secrets.py

compose() {
    docker compose --env-file /dev/null -f compose.yaml -p "$project" "$@"
}
sql() {
    compose exec -T postgres psql -XAtq -v ON_ERROR_STOP=1 -U postgres -d tuvi -c "$1"
}
cache() {
    compose exec -T redis sh -ec '
        export REDISCLI_AUTH="$(cat /run/secrets/redis)"
        exec redis-cli -e --raw "$@"
    ' sh "$@"
}
verify_data() {
    [[ $(sql "SELECT version_num FROM tuvi.alembic_version") == 0021_real_addresses ]]
    [[ $(sql "SELECT string_agg(id, ',' ORDER BY id) FROM public.qa_accounts") == qa_a,qa_b ]]
    [[ $(cache GET qa:accounts) == qa_a,qa_b ]]
}

# Abort before starting anything if a resource escapes the random namespace.
compose config --format json | python3 -c '
import json, sys
c = json.load(sys.stdin)
project = sys.argv[1]
if c["name"] != project or set(c["services"]) != {"postgres", "redis", "migrate", "api"}:
    sys.exit("Unexpected project")
for kind in ("networks", "volumes"):
    for key, item in c[kind].items():
        if item.get("external") or item.get("driver_opts") or item["name"] != project + "_" + key:
            sys.exit("Shared resource")
for service in c["services"].values():
    if service.get("container_name") or service.get("ports"):
        sys.exit("Unexpected host exposure")
    for mount in service.get("volumes", []):
        if mount["type"] == "bind" and not mount.get("read_only"):
            sys.exit("Writable bind")
' "$project"

finish() {
    local status=$? volume left
    trap - EXIT
    compose stop || status=1
    if [[ $status != 0 || ${TUVI_KEEP:-} == 1 ]]; then
        printf 'Exit %s, kept for inspection: %s, %s\n' "$status" "$project" "$work"
        exit "$status"
    fi
    # The data outlived its containers up to here. Only now may it go.
    for volume in pgdata redisdata; do
        docker volume inspect --format '{{.Name}}' "${project}_$volume"
    done
    # local: only images this project built, not the shared ones it pulled.
    compose down --volumes --rmi local
    left=$({
        docker container ls -a --format '{{.Names}}'
        docker network ls --format '{{.Name}}'
        docker volume ls --format '{{.Name}}'
        docker image ls --format '{{.Repository}}'
    } | grep -F "$project" || true)
    [[ -z $left ]] || { printf 'Still there: %s\n' "$left" >&2; exit 1; }
    rm -rf "${work:?}"
    printf 'Removed %s\n' "$project"
}
trap finish EXIT
compose up -d --wait --wait-timeout 120 postgres redis
compose build migrate
compose run --rm migrate
sql "CREATE TABLE public.qa_accounts (id text PRIMARY KEY);
     INSERT INTO public.qa_accounts VALUES ('qa_a'), ('qa_b');"
[[ $(cache CONFIG GET appendonly) == $'appendonly\nyes' ]]
[[ $(cache SET qa:accounts qa_a,qa_b) == OK ]]
verify_data

for service in redis postgres; do
    start=$SECONDS
    compose stop "$service"
    if [[ $service == redis ]]; then
        [[ $(sql 'SELECT 1') == 1 ]]
    else
        [[ $(cache PING) == PONG ]]
    fi
    compose up -d --wait --wait-timeout 120 "$service"
    verify_data
    printf '%s stop through verification: %ss\n' "$service" "$((SECONDS - start))"
done
