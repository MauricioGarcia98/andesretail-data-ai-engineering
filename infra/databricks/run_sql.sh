#!/usr/bin/env bash
# Corre un archivo .sql (sentencias separadas por ';') en el SQL Warehouse, reemplazando ${catalog}.
#   bash infra/databricks/run_sql.sh andes_prod databricks/migrations/2026_12_05_p28_orders_utc.sql
set -euo pipefail
CATALOG=${1:?catálogo}; FILE=${2:?archivo .sql}
set -a; source .env.azure; set +a
export PATH=~/bin:$PATH DATABRICKS_HOST
WH=${DATABRICKS_HTTP_PATH##*/}
sed "s/\${catalog}/$CATALOG/g; /^ *--/d" "$FILE" | tr '\n' ' ' | tr ';' '\n' | while read -r stmt; do
  [ -z "${stmt// }" ] && continue
  jq -n --arg w "$WH" --arg s "$stmt" '{warehouse_id:$w, statement:$s, wait_timeout:"50s"}' > /tmp/stmt.json
  r=$(databricks api post /api/2.0/sql/statements --json @/tmp/stmt.json)
  echo "$(echo "$r" | jq -r '.status.state') · ${stmt:0:70}… $(echo "$r" | jq -r '.result.data_array // empty | tostring' | cut -c1-60) $(echo "$r" | jq -r '.status.error.message // empty' | cut -c1-120)"
done
