# 11 · Borrar todo y cerrar el proyecto

## Antes de borrar (para el portafolio)
- [ ] Capturas de: resource group, job runs, lineage en Unity Catalog, Airflow, PR con CI verde, respuesta del agente.
- [ ] Video grabado.
- [ ] Exportar resultados chicos si querés (ej. `agg_daily_sales` a CSV en `docs/`).

## Borrar
```bash
bash infra/azure/teardown.sh        # pide escribir el nombre del resource group para confirmar
```
Verificá a los 15 min en el portal:
- [ ] `rg-andesretail-lab` no existe.
- [ ] No queda el grupo administrado `databricks-rg-dbw-andesretail-*` (se borra con el workspace).
- [ ] Key Vault en *soft delete*: `az keyvault list-deleted` → `az keyvault purge -n <kv>` si querés reutilizar el nombre.
- [ ] **Cost Management** al día siguiente: el gasto diario cae a 0.

## Apagar lo gratis que consume cuota
- Codespace: *Stop* y luego *Delete* (o dejalo detenido; cobra solo almacenamiento).

## Qué queda como evidencia
El repo: código, tests, CI, runbooks, ADRs, tutorial y capturas. 🎤 *"¿Dónde está corriendo?"* → "Lo ejecuté en Azure, lo documenté y lo borré para no generar costos; el despliegue completo es un script de 15 minutos."

---
## Cómo quedó en la ejecución real
![Antes de borrar: costo informado](../img/f7_10_costo_final_antes_de_borrar.png)
![El portal lista 18 recursos (incluye ocultos)](../img/f7_11_teardown_18_recursos.png)
![Borrado en curso](../img/f7_13_teardown_en_curso.png)

### ⚠ Verificación obligatoria (P-31)
A los 15-30 minutos de borrar, entrá a **Resource groups**. Si sigue apareciendo `databricks-rg-dbw-andesretail-*`, borralo a mano (Delete resource group). El objetivo es que quede solo `NetworkWatcherRG`, que es de Azure y gratis.
![Azure en cero](../img/f7_16_azure_en_cero.png)
