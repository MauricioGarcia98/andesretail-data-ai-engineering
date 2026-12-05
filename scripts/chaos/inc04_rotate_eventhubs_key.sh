#!/usr/bin/env bash
# INC-04: rota la clave que usa Databricks para leer Event Hubs SIN actualizar Key Vault.
# Resultado esperado: la próxima corrida de andes_pos_15min falla con SaslAuthenticationException.
set -euo pipefail; source .env.azure
az eventhubs namespace authorization-rule keys renew -g "$RG" --namespace-name "$EH_NS" --authorization-rule-name databricks-listen --key PrimaryKey -o none
echo "💥 Clave primaria de 'databricks-listen' regenerada. Esperá la próxima corrida (≤15 min) o ejecutá el job a mano."
