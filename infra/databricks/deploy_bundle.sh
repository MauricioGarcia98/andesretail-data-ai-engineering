#!/usr/bin/env bash
# Redespliega el bundle en un target (dev|prod) con las variables de este entorno.
#   bash infra/databricks/deploy_bundle.sh prod
# Es el paso 6 de setup_uc.sh por separado: para cada cambio de código, sin reconfigurar todo.
set -euo pipefail
trap 'echo "❌ falló en la línea $LINENO: $BASH_COMMAND"' ERR
TARGET=${1:?uso: deploy_bundle.sh dev|prod}
set -a; source .env.azure; set +a
export PATH=~/bin:$PATH DATABRICKS_HOST
ST_NAME=$(echo "$ADLS_ACCOUNT_URL" | sed -E 's#https://([^.]+)\..*#\1#')
export BUNDLE_VAR_landing_path="abfss://landing@$ST_NAME.dfs.core.windows.net"
export BUNDLE_VAR_eh_namespace="$EH_NS"
export BUNDLE_VAR_sql_server="$SQL_SRV.database.windows.net"
export BUNDLE_VAR_notify_email="$(az account show --query user.name -o tsv | sed 's/.*#//')"
cd databricks && databricks bundle validate -t "$TARGET" >/dev/null && databricks bundle deploy -t "$TARGET"
echo "✅ bundle desplegado en $TARGET"
