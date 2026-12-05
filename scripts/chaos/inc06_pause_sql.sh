#!/usr/bin/env bash
# INC-06: pausa la base Azure SQL (simula auto-pausa / cuota agotada).
set -euo pipefail; source .env.azure
az sql db pause -g "$RG" -s "$SQL_SRV" -n andes_ecommerce -o none 2>/dev/null || \
  echo "La oferta gratis no permite pausa manual: esperá 60 min sin conexiones (auto-pausa)."
echo "💥 Base pausada. Ejecutá andes_daily_batch y mirá el primer intento fallar y el reintento recuperarse."
