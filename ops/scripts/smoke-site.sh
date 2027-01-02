#!/usr/bin/env bash
# One made-up visitor walks through a running site: home page, preview, chart, years, overview, map.
# What must stay closed is tried as well. The chart expires by itself.
#   bash ops/scripts/smoke-site.sh https://host[:port]     CURL_CA_BUNDLE names a private CA
# SMOKE_ACCOUNTS=1 where compose.invited.yaml is layered.
set -euo pipefail
origin=${1:?Usage: smoke-site.sh https://host[:port]}
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

ask() { # expected-status path curl-arguments... The body stays in $work/body.
    local expected=$1 path=$2 status
    shift 2
    status=$(curl --noproxy '*' -sS --max-time 10 -b "$work/cookies" -c "$work/cookies" \
        -o "$work/body" -w '%{http_code}' "$@" "$origin$path") || status="no answer"
    printf '%s %s\n' "$status" "$path"
    [[ $status == "$expected" ]] || { echo "Expected $expected" >&2; exit 1; }
}
field() { python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$work/body" "$1"; }

ask 200 /health/ready
ask 200 /
post=(-H 'Content-Type: application/json' -H 'X-Tuvi-Preview: 1')
ask 200 /v1/charts/preview "${post[@]}" --data-binary @contracts/examples/preview-solar.json
order=$(printf '{"preview_id":"%s","expected_rules_version":"%s","confirmed":true}' \
    "$(field preview_id)" "$(field rules_version)")
ask 201 /v1/charts "${post[@]}" -H "Idempotency-Key: $(python3 -c 'import uuid; print(uuid.uuid4())')" -d "$order"
chart=$(field chart_version_id)
ask 200 "/v1/charts/$chart"
ask 200 "/v1/charts/$chart/periods?year=2027"
ask 200 "/v1/charts/$chart/overview"
ask 200 "/v1/charts/$chart/map"
for path in /docs /openapi.json /internal/status /v1/internal/status /quan-tri /v1/admin/me; do
    ask 404 "$path"
done
if [[ ${SMOKE_ACCOUNTS:-0} == 1 ]]; then # Where people have accounts, and nobody is signed in here.
    ask 401 /v1/me
    ask 200 /v1/products
    ask 404 /v1/payments/webhook -H 'Content-Type: application/json' -d '{}'
else
    ask 404 /v1/me
fi
echo "The site answers as it should"
