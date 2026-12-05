#!/usr/bin/env bash
# Prueba cada dataset contra el warehouse y despliega (o actualiza) el dashboard AI/BI.
#   bash dashboards/deploy_dashboard.sh andes_prod
set -euo pipefail
trap 'echo "❌ falló en la línea $LINENO: $BASH_COMMAND"' ERR
CATALOG=${1:-andes_prod}; SCHEMA=gold; NAME="AndesRetail · Ventas y quiebres"
set -a; source .env.azure; set +a; export PATH=~/bin:$PATH DATABRICKS_HOST
WH=${DATABRICKS_HTTP_PATH##*/}
python3 dashboards/generar_dashboard.py > dashboards/ventas_y_quiebres.lakeview.json
FILE=dashboards/ventas_y_quiebres.lakeview.json

echo "▶ 1/3 Pruebo cada dataset (catálogo $CATALOG.$SCHEMA)"
for i in $(jq -r '.datasets | keys[]' $FILE); do
  name=$(jq -r ".datasets[$i].name" $FILE); sql=$(jq -r ".datasets[$i].queryLines | join(\"\")" $FILE)
  jq -n --arg w "$WH" --arg s "SELECT count(*) AS filas FROM ($sql)" --arg c "$CATALOG" --arg sc "$SCHEMA" \
     '{warehouse_id:$w, statement:$s, catalog:$c, schema:$sc, wait_timeout:"50s"}' > /tmp/ds.json
  r=$(databricks api post /api/2.0/sql/statements --json @/tmp/ds.json)
  st=$(echo "$r" | jq -r .status.state); n=$(echo "$r" | jq -r '.result.data_array[0][0] // "-"')
  echo "   $name: $st · $n filas $(echo "$r" | jq -r '.status.error.message // empty')"
  [ "$st" = "SUCCEEDED" ] && [ "$n" != "0" ] || { echo "❌ dataset $name roto o vacío: no despliego"; exit 1; }
done

echo "▶ 2/3 Creo o actualizo el dashboard"
ME=$(databricks current-user me -o json | jq -r .userName); DIR="/Workspace/Users/$ME/andesretail"
databricks workspace mkdirs "$DIR"
ID=$(databricks lakeview list -o json | jq -r --arg n "$NAME" '[.[] | select(.display_name==$n)][0].dashboard_id // empty')
if [ -z "$ID" ]; then
  ID=$(databricks lakeview create --display-name "$NAME" --warehouse-id "$WH" \
        --dataset-catalog "$CATALOG" --dataset-schema "$SCHEMA" \
        --serialized-dashboard "$(cat $FILE)" --json "{\"parent_path\": \"$DIR\"}" -o json | jq -r .dashboard_id)
else
  databricks lakeview update "$ID" --dataset-catalog "$CATALOG" --dataset-schema "$SCHEMA" \
        --serialized-dashboard "$(cat $FILE)" -o json > /dev/null
fi
echo "▶ 3/3 Publico"
databricks lakeview publish "$ID" --warehouse-id "$WH" -o json > /dev/null
echo "✅ $DATABRICKS_HOST/dashboardsv3/$ID/published"   # sin /sql/: con /sql/ da "Page not found"
echo "DASHBOARD_ID=$ID" > dashboards/.last_dashboard_id
