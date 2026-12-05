#!/usr/bin/env bash
# =============================================================================
# Configura Databricks (Unity Catalog, secretos, SQL Warehouse) y despliega el bundle.
# Correr en Azure Cloud Shell, desde la raíz del repo, DESPUÉS de deploy.sh:
#   bash infra/databricks/setup_uc.sh
# Autenticación: la CLI de Databricks usa tu sesión de `az` (auth type azure-cli): sin tokens a mano.
# =============================================================================
set -euo pipefail
trap 'echo "❌ falló en la línea $LINENO: $BASH_COMMAND"' ERR
set -a; source .env.azure; set +a
ST_NAME=$(echo "$ADLS_ACCOUNT_URL" | sed -E 's#https://([^.]+)\..*#\1#')
export DATABRICKS_HOST

echo "▶ 0/7 CLI de Databricks"
export PATH=~/bin:$PATH
if ! command -v databricks >/dev/null; then
  # El instalador oficial necesita sudo (no hay en Cloud Shell): se descarga el binario del release (P-10)
  V=$(curl -fsSL https://api.github.com/repos/databricks/cli/releases/latest | grep -o '"tag_name": *"v[^"]*"' | grep -o 'v[0-9.]*')
  mkdir -p ~/bin && curl -fsSL -o /tmp/dbcli.zip "https://github.com/databricks/cli/releases/download/$V/databricks_cli_${V#v}_linux_amd64.zip"
  unzip -o -q /tmp/dbcli.zip databricks -d ~/bin
fi
databricks version
databricks current-user me --output json | grep userName

echo "▶ 1/7 Credencial de almacenamiento (Access Connector = identidad administrada, sin claves)"
databricks storage-credentials get cred_andesretail >/dev/null 2>&1 || \
databricks storage-credentials create --json "{\"name\":\"cred_andesretail\",\"azure_managed_identity\":{\"access_connector_id\":\"$ACCESS_CONNECTOR_ID\"},\"comment\":\"AndesRetail: acceso a ADLS\"}" >/dev/null

echo "▶ 2/7 External locations landing y lakehouse"
for C in landing lakehouse; do
  databricks external-locations get "$C" >/dev/null 2>&1 || \
  databricks external-locations create "$C" "abfss://$C@$ST_NAME.dfs.core.windows.net/" cred_andesretail >/dev/null
done

echo "▶ 3/7 Catálogos andes_dev y andes_prod (aislamiento de entornos)"
for E in dev prod; do
  databricks catalogs get "andes_$E" >/dev/null 2>&1 || \
  databricks catalogs create "andes_$E" --storage-root "abfss://lakehouse@$ST_NAME.dfs.core.windows.net/$E" >/dev/null
done

echo "▶ 4/7 Key Vault: rol para la app AzureDatabricks + secret scope andes-kv"
# 2ff814a6-... es el ID fijo de la aplicación "AzureDatabricks" en Entra ID (igual en todos los tenants)
az role assignment create --assignee 2ff814a6-3304-4ab8-85cb-cd0e6f879c1d --role "Key Vault Secrets User" --scope "$KEYVAULT_ID" -o none
databricks secrets list-scopes -o json | jq -e '.[] | select(.name=="andes-kv")' >/dev/null || \
databricks secrets create-scope --json "{\"scope\":\"andes-kv\",\"scope_backend_type\":\"AZURE_KEYVAULT\",\"backend_azure_keyvault\":{\"resource_id\":\"$KEYVAULT_ID\",\"dns_name\":\"$KEYVAULT_URI\"}}"

echo "▶ 5/7 SQL Warehouse serverless 2X-Small, auto-stop 10 min (para dbt, dashboards y el agente)"
# jq para leer JSON (no grep: la salida viene con espacios y el patrón no matcheaba → P-12)
WH_ID=$(databricks warehouses list -o json | jq -r '.[] | select(.name=="wh-andes") | .id' | head -1)
if [ -z "$WH_ID" ]; then
  WH_ID=$(databricks warehouses create --json '{"name":"wh-andes","cluster_size":"2X-Small","enable_serverless_compute":true,"warehouse_type":"PRO","auto_stop_mins":10,"max_num_clusters":1}' --no-wait -o json | jq -r .id)
fi
grep -q DATABRICKS_HTTP_PATH .env.azure && sed -i '/DATABRICKS_HTTP_PATH/d' .env.azure
echo "DATABRICKS_HTTP_PATH='/sql/1.0/warehouses/$WH_ID'" >> .env.azure

echo "▶ 6/7 Deploy del bundle (target dev) con las variables de este entorno"
export BUNDLE_VAR_landing_path="abfss://landing@$ST_NAME.dfs.core.windows.net"
export BUNDLE_VAR_eh_namespace="$EH_NS"
export BUNDLE_VAR_sql_server="$SQL_SRV.database.windows.net"
export BUNDLE_VAR_notify_email="$(az account show --query user.name -o tsv | sed 's/.*#//')"
(cd databricks && databricks bundle validate -t dev && databricks bundle deploy -t dev)

echo "▶ 7/7 Job andes_setup en dev y prod (esquemas, volumen de checkpoints, tablas ops)"
(cd databricks && databricks bundle run -t dev andes_setup --params catalog=andes_dev && \
                  databricks bundle run -t dev andes_setup --params catalog=andes_prod)
echo "✅ Databricks listo. Siguiente: generar datos (tutorial 04, paso 4) y correr los jobs (tutorial 06)."
