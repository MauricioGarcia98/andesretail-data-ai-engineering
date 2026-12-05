#!/usr/bin/env bash
# Borra TODO el laboratorio. Hacelo apenas termines de grabar: lo que existe, cobra.
# Borra el resource group (y con él storage, Event Hubs, SQL, Key Vault, VM, Databricks).
set -euo pipefail
RG="${RG:-rg-andesretail-lab}"
read -r -p "Vas a borrar el resource group $RG y TODO su contenido. Escribí el nombre para confirmar: " ok
[ "$ok" = "$RG" ] || { echo "Cancelado."; exit 1; }
az group delete -n "$RG" --yes --no-wait
echo "Borrado en curso (5-15 min). Verificá en el portal que no quede el grupo 'databricks-rg-*' administrado."
# Key Vault queda en 'soft delete' 90 días: para reutilizar el nombre → az keyvault purge -n <kv>
