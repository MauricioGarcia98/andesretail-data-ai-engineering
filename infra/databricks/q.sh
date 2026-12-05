#!/usr/bin/env bash
# Consultas rápidas al SQL Warehouse desde Cloud Shell: bash infra/databricks/q.sh "SELECT ..." ["SELECT ..."]
set -euo pipefail
set -a; source .env.azure; set +a; export PATH=~/bin:$PATH DATABRICKS_HOST
WH=${DATABRICKS_HTTP_PATH##*/}
for s in "$@"; do
  jq -n --arg w "$WH" --arg s "$s" '{warehouse_id:$w, statement:$s, wait_timeout:"50s"}' > /tmp/q.json
  databricks api post /api/2.0/sql/statements --json @/tmp/q.json \
    | jq -r '"[\(.status.state)] " + ((.manifest.schema.columns // []) | map(.name) | join(" | ")), (.result.data_array // [] | .[] | map(tostring) | join(" | ")), (.status.error.message // empty)' | cut -c1-220
done
