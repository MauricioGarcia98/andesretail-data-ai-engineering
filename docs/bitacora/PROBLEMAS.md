# PROBLEMAS

### P-01 · 2026-12-05 · F3 · La alerta de presupuesto no se crea por CLI
- **Síntoma:** el bloque 2 de `deploy.sh` mostró `(crear la alerta desde el portal: Cost Management → Budgets)`: `az consumption budget create` falló (el script oculta el error con `2>/dev/null` para no frenar el despliegue).
- **Hipótesis:** el comando de presupuesto a nivel resource group requiere que el proveedor `Microsoft.Consumption` esté registrado y que el grupo tenga historial de costos; además la CLI de consumo está en preview.
- **Solución aplicada:** crear el presupuesto desde el portal (Camino A en A-004).
- **Por qué así:** la alerta de gasto es una protección, no puede depender de un comando en preview. En la v2 se crea con Bicep/Terraform (`Microsoft.Consumption/budgets`), que es estable.
- **Lección:** un `2>/dev/null` hace que un script "no falle", pero esconde el problema: siempre imprimir el aviso (como hace el script) y verificar.

### P-02 · 2026-12-05 · F3 · `deploy.sh` se corta al crear el event hub
- **Síntoma (mensaje exacto):**
  `ERROR: (RequestJsonDeserializationFailure) Failed to deserialize input. Got error message: Required property 'cleanupPolicy' not found in JSON. Path 'properties.retentionDescription'`
  📸 `docs/img/f3_03_error_eventhub_cleanuppolicy.png`
- **Primera hipótesis (descartada):** permisos o proveedor `Microsoft.EventHub` sin registrar → no: el namespace se había creado bien, falló solo el event hub.
- **Causa raíz:** la API de Event Hubs cambió: cuando se pasa `--retention-time`, ahora exige también la política de limpieza (`Delete` = borrar por tiempo, o `Compact` = quedarse con el último mensaje por clave).
- **Solución:** agregar `--cleanup-policy Delete` (commit "fix(infra): cleanup-policy en event hub").
- **Por qué Delete y no Compact:** las ventas son eventos (cada uno cuenta), no un "estado actual por clave". Compact borraría ventas viejas de la misma tienda.
- **Problema secundario detectado:** el script usa un sufijo aleatorio; re-ejecutarlo crearía un segundo storage. Se agregó el aviso del `SUFFIX` y se re-ejecutó con `SUFFIX=17202`.
- **Va al tutorial como:** 💥 Error común del capítulo 04.
