#!/usr/bin/env bash
# =============================================================================
# Guardián de costos: tope de gasto por proyecto (por resource group).
#
#   RG=rg-andesretail-lab AMOUNT=10 bash infra/azure/budget_guard.sh
#
# Qué crea y por qué:
#   1. Presupuesto (Budget) sobre el resource group: avisa por mail al 50%, 80% y 100% del gasto real
#      y al 100% del gasto PRONOSTICADO (te avisa antes de llegar).
#   2. Al 100% real dispara un Action Group → webhook → runbook de Azure Automation que BORRA el
#      resource group completo. Es la única forma de tener un "tope duro": Azure, por diseño, no corta
#      el servicio en suscripciones pay-as-you-go; un presupuesto solo avisa.
#
# ⚠️ Limitación honesta: los datos de costo se actualizan cada 8-24 h. El borrado automático es una red
#    de seguridad, no un corte instantáneo: el hábito sigue siendo apagar/borrar al terminar.
# Reutilizable en todos los proyectos de la serie (solo cambia RG).
# =============================================================================
set -euo pipefail
trap 'echo "❌ falló en la línea $LINENO: $BASH_COMMAND"' ERR

RG="${RG:-rg-andesretail-lab}"
AMOUNT="${AMOUNT:-10}"
# Cuentas Microsoft personales aparecen como 'live.com#mail@...': se quita el prefijo (P-08)
EMAIL="${EMAIL:-$(az account show --query user.name -o tsv | sed 's/.*#//')}"
SUB=$(az account show --query id -o tsv)
LOC=$(az group show -n "$RG" --query location -o tsv)
AA="aa-guard-${RG#rg-}"; AA="${AA:0:50}"
RB="borrar-resource-group"
AG="ag-guard-${RG#rg-}"
BASE="https://management.azure.com/subscriptions/$SUB/resourceGroups/$RG/providers"
RG_ID="/subscriptions/$SUB/resourceGroups/$RG"

echo "▶ 1/6 Cuenta de Azure Automation $AA (identidad administrada, plan Basic: 500 min gratis/mes)"
az rest --method put --url "$BASE/Microsoft.Automation/automationAccounts/$AA?api-version=2023-11-01" \
  --body "{\"location\":\"$LOC\",\"identity\":{\"type\":\"SystemAssigned\"},\"properties\":{\"sku\":{\"name\":\"Basic\"}}}" -o none
sleep 20
AA_PRINCIPAL=$(az rest --method get --url "$BASE/Microsoft.Automation/automationAccounts/$AA?api-version=2023-11-01" --query identity.principalId -o tsv)

echo "▶ 2/6 Permiso: la identidad de Automation puede borrar SOLO este resource group (Contributor en el RG)"
az role assignment create --assignee-object-id "$AA_PRINCIPAL" --assignee-principal-type ServicePrincipal \
  --role Contributor --scope "$RG_ID" -o none

echo "▶ 3/6 Runbook $RB (PowerShell): borra el resource group"
az rest --method put --url "$BASE/Microsoft.Automation/automationAccounts/$AA/runbooks/$RB?api-version=2023-11-01" \
  --body "{\"location\":\"$LOC\",\"properties\":{\"runbookType\":\"PowerShell\",\"logProgress\":false,\"logVerbose\":false}}" -o none
cat > /tmp/runbook.ps1 <<EOF
param([object]\$WebhookData)
# Se ejecuta cuando el presupuesto de $RG llega al 100%.
Connect-AzAccount -Identity | Out-Null
Write-Output "Presupuesto de $AMOUNT USD superado: borrando $RG"
Remove-AzResourceGroup -Name "$RG" -Force
EOF
az rest --method put --url "$BASE/Microsoft.Automation/automationAccounts/$AA/runbooks/$RB/draft/content?api-version=2023-11-01" \
  --headers "Content-Type=text/powershell" --body @/tmp/runbook.ps1 -o none
az rest --method post --url "$BASE/Microsoft.Automation/automationAccounts/$AA/runbooks/$RB/publish?api-version=2023-11-01" -o none

echo "▶ 4/6 Webhook del runbook (URL secreta que dispara la ejecución)"
WH_URI=$(az rest --method post --url "$BASE/Microsoft.Automation/automationAccounts/$AA/webhooks/generateUri?api-version=2015-10-31" -o tsv)
EXP=$(date -u -d '+1 year' +%Y-%m-%dT%H:%M:%SZ)
az rest --method put --url "$BASE/Microsoft.Automation/automationAccounts/$AA/webhooks/presupuesto-100?api-version=2015-10-31" \
  --body "{\"name\":\"presupuesto-100\",\"properties\":{\"isEnabled\":true,\"uri\":\"$WH_URI\",\"expiryTime\":\"$EXP\",\"runbook\":{\"name\":\"$RB\"}}}" -o none

echo "▶ 5/6 Action Group $AG (mail + webhook)"
az monitor action-group create -n "$AG" -g "$RG" --short-name guard \
  --action email avisar "$EMAIL" --action webhook borrar "$WH_URI" usecommonalertschema -o none
AG_ID=$(az monitor action-group show -n "$AG" -g "$RG" --query id -o tsv)

echo "▶ 6/6 Presupuesto de $AMOUNT USD sobre $RG (mails a $EMAIL)"
START=$(date -u +%Y-%m-01T00:00:00Z); END=$(date -u -d '+1 year' +%Y-%m-01T00:00:00Z)
cat > /tmp/budget.json <<EOF
{"properties":{"category":"Cost","amount":$AMOUNT,"timeGrain":"Monthly",
 "timePeriod":{"startDate":"$START","endDate":"$END"},
 "notifications":{
  "real50":  {"enabled":true,"operator":"GreaterThanOrEqualTo","threshold":50, "thresholdType":"Actual",    "contactEmails":["$EMAIL"]},
  "real80":  {"enabled":true,"operator":"GreaterThanOrEqualTo","threshold":80, "thresholdType":"Actual",    "contactEmails":["$EMAIL"]},
  "pron100": {"enabled":true,"operator":"GreaterThanOrEqualTo","threshold":100,"thresholdType":"Forecasted","contactEmails":["$EMAIL"]},
  "real100": {"enabled":true,"operator":"GreaterThanOrEqualTo","threshold":100,"thresholdType":"Actual",    "contactEmails":["$EMAIL"],"contactGroups":["$AG_ID"]}
 }}}
EOF
az rest --method put --url "$BASE/Microsoft.Consumption/budgets/tope-${AMOUNT}usd?api-version=2023-05-01" --body @/tmp/budget.json -o none

echo "✅ Guardián activo: avisos 50/80/100% a $EMAIL y borrado automático de $RG al superar $AMOUNT USD."
echo "   Probar el runbook SIN borrar nada: no se prueba en este RG; ver tutorial (cap. 04, guardián de costos)."
