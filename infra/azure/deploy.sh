#!/usr/bin/env bash
# =============================================================================
# Crea TODA la infraestructura de AndesRetail en Azure. Pensado para Azure Cloud Shell (Bash),
# que ya trae `az` logueado: no instalás nada en tu PC.
#
#   bash infra/azure/deploy.sh            # crea todo
#   bash infra/azure/teardown.sh          # borra todo (¡hacelo al terminar!)
#
# Por qué un script y no clics en el portal: es repetible (lo corrés de nuevo y obtenés lo mismo),
# documenta exactamente qué existe y sirve de base para pasar a Terraform/Bicep (siguiente paso).
# El tutorial muestra también cada recurso en el portal para que entiendas qué creó.
# =============================================================================
set -euo pipefail
trap 'echo "❌ falló en la línea $LINENO: $BASH_COMMAND"' ERR

LOCATION="${LOCATION:-eastus2}"          # región barata y con todos los servicios
# Azure SQL a veces no acepta servidores nuevos en una región con alta demanda (P-03):
# se separa su región. La latencia entre regiones de EE.UU. (~10-30 ms) no afecta una carga batch.
SQL_LOCATION="${SQL_LOCATION:-eastus2}"
RG="${RG:-rg-andesretail-lab}"
SUFFIX="${SUFFIX:-$RANDOM}"              # nombres globales únicos (storage, keyvault, sql)
# Si el script falla a mitad de camino, re-ejecutalo con el MISMO sufijo: SUFFIX=<n> bash infra/azure/deploy.sh
# (si no, crea un segundo storage/namespace con otro número). Los comandos "create" son re-ejecutables.
echo "SUFFIX=$SUFFIX  (anotalo: lo necesitás para re-ejecutar)"
ST="stadesretail${SUFFIX}"               # storage: solo minúsculas y números, 3-24 chars
EH_NS="evh-andesretail-${SUFFIX}"
SQL_SRV="${SQL_SRV:-sql-andesretail-${SUFFIX}}"   # se le agrega la región al crearlo
SQL_DB="andes_ecommerce"
KV="kv-andesretail-${SUFFIX}"
DBW="dbw-andesretail"
VM="vm-airflow"
TAGS="proyecto=andesretail-lab duenio=mauricio vence=$(date -d '+14 days' +%F)"
BUDGET_USD="${BUDGET_USD:-10}"

echo "▶ 1/9 Resource group $RG ($LOCATION)"
# Todos los "create" que no son re-ejecutables van con "show || create" (P-05).
# Un resource group = una "carpeta" con todo el proyecto. Borrarlo borra todo → cero sorpresas en la factura.
az group create -n "$RG" -l "$LOCATION" --tags $TAGS -o none

echo "▶ 2/9 Alerta de presupuesto (${BUDGET_USD} USD)"
echo "  → se crea al final con infra/azure/budget_guard.sh (avisos + borrado automático, ver P-01)"

echo "▶ 3/9 Storage ADLS Gen2 $ST (contenedores landing y lakehouse)"
# --hns true = Hierarchical Namespace → es lo que convierte un Blob Storage en Data Lake Gen2
# (carpetas reales, permisos por carpeta, renombres atómicos que necesita Spark/Delta).
az storage account create -n "$ST" -g "$RG" -l "$LOCATION" --sku Standard_LRS --kind StorageV2 \
  --hns true --min-tls-version TLS1_2 --allow-blob-public-access false --tags $TAGS -o none
for c in landing lakehouse; do
  az storage container create --account-name "$ST" -n "$c" --auth-mode login -o none
done
ME=$(az ad signed-in-user show --query id -o tsv)
ST_ID=$(az storage account show -n "$ST" -g "$RG" --query id -o tsv)
# Tu usuario necesita rol de DATOS (no alcanza con ser Owner de la suscripción) para que el
# generador escriba con `az login`. Error típico: "AuthorizationPermissionMismatch".
az role assignment create --assignee "$ME" --role "Storage Blob Data Contributor" --scope "$ST_ID" -o none

echo "▶ 4/9 Event Hubs Standard $EH_NS (Kafka) + tópico pos-sales"
# Standard (no Basic): Basic NO soporta el protocolo Kafka.
az eventhubs namespace create -n "$EH_NS" -g "$RG" -l "$LOCATION" --sku Standard --capacity 1 --tags $TAGS -o none
# --cleanup-policy es obligatorio cuando se indica --retention-time (ver docs/bitacora/PROBLEMAS.md P-02)
az eventhubs eventhub create -n pos-sales --namespace-name "$EH_NS" -g "$RG" --partition-count 4 \
  --cleanup-policy Delete --retention-time 72 -o none
# 4 particiones: hasta 4 consumidores en paralelo. Más particiones no se pueden reducir después.
# Dos políticas con privilegio mínimo: el generador solo ENVÍA, Databricks solo ESCUCHA.
az eventhubs namespace authorization-rule create --namespace-name "$EH_NS" -g "$RG" -n generator-send --rights Send -o none
az eventhubs namespace authorization-rule create --namespace-name "$EH_NS" -g "$RG" -n databricks-listen --rights Listen -o none

echo "▶ 5/9 Azure SQL (oferta gratis) $SQL_SRV/$SQL_DB"
SQL_ADMIN="andesadmin"
SQL_PASS="$(openssl rand -base64 18 | tr -dc 'A-Za-z0-9' | head -c 16)Aa1!"
# Algunas regiones rechazan servidores SQL nuevos por capacidad (P-03): se prueban varias en orden.
SQL_CREATED=""
for R in $SQL_LOCATION ${SQL_FALLBACK_LOCATIONS:-westus2 centralus canadacentral brazilsouth}; do
  CANDIDATE="${SQL_SRV}-${R}"
  if az sql server create -n "$CANDIDATE" -g "$RG" -l "$R" -u "$SQL_ADMIN" -p "$SQL_PASS" --tags $TAGS -o none 2>/tmp/sqlerr; then
    SQL_SRV="$CANDIDATE"; SQL_LOCATION="$R"; SQL_CREATED=1; echo "  servidor SQL creado en $R: $SQL_SRV"; break
  else
    echo "  $R rechazó la creación: $(grep -o 'Code: [A-Za-z]*' /tmp/sqlerr | head -1)"
  fi
done
[ -n "$SQL_CREATED" ] || { echo "Ninguna región aceptó Azure SQL. Ver P-03 en la bitácora."; exit 1; }
# --use-free-limit: 100.000 vCore-s/mes gratis. AutoPause al agotarse → nunca te cobra de más.
az sql db create -n "$SQL_DB" -s "$SQL_SRV" -g "$RG" --edition GeneralPurpose --compute-model Serverless \
  --family Gen5 --capacity 2 --use-free-limit --free-limit-exhaustion-behavior AutoPause --auto-pause-delay 60 -o none
# Firewall: servicios de Azure (Databricks) + tu IP actual (Codespaces cambia de IP: ver tutorial).
az sql server firewall-rule create -s "$SQL_SRV" -g "$RG" -n AllowAzure --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0 -o none

echo "▶ 6/9 Key Vault $KV (todos los secretos)"
az keyvault show -n "$KV" -o none 2>/dev/null || az keyvault create -n "$KV" -g "$RG" -l "$LOCATION" --enable-rbac-authorization true --tags $TAGS -o none
KV_ID=$(az keyvault show -n "$KV" --query id -o tsv)
az role assignment create --assignee "$ME" --role "Key Vault Secrets Officer" --scope "$KV_ID" -o none
sleep 30  # los roles tardan en propagarse; sin esta espera el próximo comando da 403
EH_LISTEN=$(az eventhubs namespace authorization-rule keys list --namespace-name "$EH_NS" -g "$RG" --authorization-rule-name databricks-listen --query primaryConnectionString -o tsv)
EH_SEND=$(az eventhubs namespace authorization-rule keys list --namespace-name "$EH_NS" -g "$RG" --authorization-rule-name generator-send --query primaryConnectionString -o tsv)
az keyvault secret set --vault-name "$KV" -n eventhubs-listen-connection-string --value "$EH_LISTEN" -o none
az keyvault secret set --vault-name "$KV" -n eventhubs-send-connection-string --value "$EH_SEND" -o none
az keyvault secret set --vault-name "$KV" -n sql-admin-password --value "$SQL_PASS" -o none
az keyvault secret set --vault-name "$KV" -n sql-reader-user --value "$SQL_ADMIN" -o none
az keyvault secret set --vault-name "$KV" -n sql-reader-password --value "$SQL_PASS" -o none

echo "▶ 7/9 Databricks workspace $DBW (tier trial = Premium 14 días con DBUs gratis)"
az extension add -n databricks -y -o none 2>/dev/null || true
az databricks workspace show -n "$DBW" -g "$RG" -o none 2>/dev/null || az databricks workspace create -n "$DBW" -g "$RG" -l "$LOCATION" --sku trial --tags $TAGS -o none
DBW_URL=$(az databricks workspace show -n "$DBW" -g "$RG" --query workspaceUrl -o tsv)

echo "▶ 8/9 Access Connector (identidad de Databricks para leer ADLS sin claves)"
az databricks access-connector show -n ac-andesretail -g "$RG" -o none 2>/dev/null || az databricks access-connector create -n ac-andesretail -g "$RG" -l "$LOCATION" --identity-type SystemAssigned -o none
AC_PRINCIPAL=$(az databricks access-connector show -n ac-andesretail -g "$RG" --query identity.principalId -o tsv)
az role assignment create --assignee-object-id "$AC_PRINCIPAL" --assignee-principal-type ServicePrincipal \
  --role "Storage Blob Data Contributor" --scope "$ST_ID" -o none

echo "▶ 9/9 VM para Airflow $VM (B2ms, 8 GB; se apaga sola a las 23:59)"
# Por qué una VM: Azure dejó de permitir crear Airflow administrado en Data Factory desde el 1/1/2026.
# Capacidad: no todos los tamaños de VM están disponibles en todas las regiones (P-06).
# Se prueban combinaciones región × tamaño hasta que una funcione.
if ! az vm show -n "$VM" -g "$RG" -o none 2>/dev/null; then
  VM_OK=""
  for VR in ${VM_LOCATIONS:-$LOCATION centralus eastus}; do
    for VS in ${VM_SIZES:-Standard_B2ms Standard_B2as_v2 Standard_D2as_v5}; do
      echo "  probando VM $VS en $VR..."
      if az vm create -n "$VM" -g "$RG" -l "$VR" --image Ubuntu2404 --size "$VS" \
          --admin-username andes --generate-ssh-keys --assign-identity --public-ip-sku Standard \
          --custom-data infra/azure/cloud-init-airflow.yaml --tags $TAGS -o none 2>/tmp/vmerr; then
        VM_OK=1; echo "  VM creada: $VS en $VR"; break 2
      else
        echo "  rechazada: $(grep -o 'SkuNotAvailable\|QuotaExceeded\|OperationNotAllowed' /tmp/vmerr | head -1)"
      fi
    done
  done
  [ -n "$VM_OK" ] || { echo "Ninguna combinación región/tamaño de VM disponible. Ver P-06."; exit 1; }
fi
az vm auto-shutdown -g "$RG" -n "$VM" --time 0259 -o none   # 02:59 UTC = 23:59 ART
VM_PRINCIPAL=$(az vm show -g "$RG" -n "$VM" --query identity.principalId -o tsv)
az role assignment create --assignee "$VM_PRINCIPAL" --role "Storage Blob Data Reader" --scope "$ST_ID" -o none
# Puerto 8080 SOLO desde tu IP (nunca abierto a internet: Airflow tiene credenciales de todo).
# OJO: en Cloud Shell, ifconfig.me devuelve la IP de Cloud Shell, no la tuya (P-07). Pasá la tuya: MY_IP=x.x.x.x
MYIP="${MY_IP:-$(curl -s ifconfig.me)}"
az vm open-port -g "$RG" -n "$VM" --port 8080 --priority 900 -o none
az network nsg rule update -g "$RG" --nsg-name "${VM}NSG" -n open-port-8080 --source-address-prefixes "$MYIP/32" -o none 2>/dev/null || true

cat > .env.azure <<EOF
# Generado por deploy.sh — NO subir a git (.gitignore lo excluye)
# Valores entre comillas simples: las connection strings tienen ';' y '$' (P-09)
RG='$RG'
ADLS_ACCOUNT_URL='https://$ST.dfs.core.windows.net'
KAFKA_BOOTSTRAP='$EH_NS.servicebus.windows.net:9093'
KAFKA_SASL_USERNAME='\$ConnectionString'
KAFKA_SASL_PASSWORD='$EH_SEND'
SQL_URL='mssql+pymssql://$SQL_ADMIN:$SQL_PASS@$SQL_SRV.database.windows.net:1433/$SQL_DB'
KEYVAULT='$KV'
KEYVAULT_URI='https://$KV.vault.azure.net/'
KEYVAULT_ID='$KV_ID'
EH_NS='$EH_NS'
SQL_SRV='$SQL_SRV'
DATABRICKS_HOST='https://$DBW_URL'
ACCESS_CONNECTOR_ID='$(az databricks access-connector show -n ac-andesretail -g "$RG" --query id -o tsv)'
AIRFLOW_URL='http://$(az vm show -d -g "$RG" -n "$VM" --query publicIps -o tsv):8080'
EOF
RG="$RG" AMOUNT="$BUDGET_USD" bash infra/azure/budget_guard.sh
echo "✅ Listo. Variables en .env.azure — siguiente paso: tutorial 05 (Databricks + Unity Catalog)."
