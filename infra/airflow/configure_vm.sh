#!/usr/bin/env bash
# Configura Airflow en la VM (se ejecuta DENTRO de la VM vía `az vm run-command`, ver tutorial cap. 07):
#   - actualiza el código, arregla permisos de logs, reconstruye contenedores
#   - crea la conexión a Databricks y las variables que usan los DAGs
# Parámetros (variables de entorno): DATABRICKS_HOST DATABRICKS_TOKEN DATABRICKS_HTTP_PATH ADLS_ACCOUNT_URL
: "${DATABRICKS_HOST:?falta DATABRICKS_HOST}" "${DATABRICKS_TOKEN:?falta DATABRICKS_TOKEN}" "${DATABRICKS_HTTP_PATH:?falta DATABRICKS_HTTP_PATH}"   # P-25: sin esto la conexión se creaba vacía
set -euo pipefail
cd /opt/andes && git pull -q
cd infra/airflow
mkdir -p logs && chown -R 50000:0 logs
# Secretos de Airflow: se generan UNA vez y se conservan (si cambian, se invalidan sesiones y conexiones)
touch .env
get() { grep "^$1=" .env | cut -d= -f2- || true; }   # || true: si no existe, vacío (con set -e, grep sin match cortaba el script)
JWT=$(get AIRFLOW_JWT_SECRET); [ -n "$JWT" ] || JWT=$(openssl rand -hex 32)
API=$(get AIRFLOW_API_SECRET_KEY); [ -n "$API" ] || API=$(openssl rand -hex 32)
FER=$(get AIRFLOW_FERNET_KEY); [ -n "$FER" ] || FER=$(openssl rand -base64 32 | tr '+/' '-_')
cat > .env <<ENV
AIRFLOW_UID=50000
ADLS_ACCOUNT_URL=${ADLS_ACCOUNT_URL}
AIRFLOW_JWT_SECRET=${JWT}
AIRFLOW_API_SECRET_KEY=${API}
AIRFLOW_FERNET_KEY=${FER}
ENV
chmod 600 .env
mkdir -p auth && chown 50000:0 auth && chmod 700 auth   # P-23: contraseña de la UI persistente
docker compose up -d --build
sleep 40
AF="docker compose exec -T scheduler airflow"
$AF connections delete databricks_default >/dev/null 2>&1 || true
$AF connections add databricks_default --conn-type databricks --conn-host "$DATABRICKS_HOST" --conn-password "$DATABRICKS_TOKEN"
$AF variables set andes_catalog andes_prod
$AF variables set dbt_target prod
$AF variables set databricks_http_path "$DATABRICKS_HTTP_PATH"
$AF dags unpause andes_daily
$AF dags list | grep andes
