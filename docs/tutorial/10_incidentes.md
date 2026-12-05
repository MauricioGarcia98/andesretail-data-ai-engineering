# 10 · Operar: romper y arreglar

> Esta es la parte que te diferencia. Cualquiera arma un pipeline que anda; pocos pueden mostrar **cómo lo operan cuando se rompe**.

## El ciclo de vida de un incidente (siempre igual)
1. **Detectar** (alerta, DAG rojo, ticket, agente de IA) → 2. **Contener** (que no empeore; avisar al negocio) → 3. **Diagnosticar** (de lo simple a lo complejo) → 4. **Reproducir en dev** (test que falla) → 5. **Arreglar** (PR + CI) → 6. **Desplegar** (CD) → 7. **Reprocesar** (idempotente) → 8. **Postmortem** (sin culpables) y prevención.

## Registro del incidente (nuestro "Jira")
```sql
INSERT INTO andes_prod.ops.incidents VALUES
 ('INC-04', current_timestamp(), 'SEV-1', 'Streaming POS sin datos desde 10:15',
  'andes_pos_15min en rojo, SaslAuthenticationException', NULL, NULL, 'investigating',
  'docs/runbooks/INC-04_credencial_event_hubs_rotada.md', NULL);
```
El agente de IA lo ve con `open_incidents`.

## Los 6 incidentes
| # | Qué se rompe | Provocar | Runbook |
|---|---|---|---|
| INC-01 | proveedor cambia columnas | `python -m andes_gen files --drift` | [INC-01](../runbooks/INC-01_schema_drift_proveedor.md) |
| INC-02 | ventas duplicadas | `python -m andes_gen pos --minutes 2 --chaos duplicates` | [INC-02](../runbooks/INC-02_eventos_duplicados.md) |
| INC-03 | ventas tardías | `python -m andes_gen pos --minutes 2 --chaos late` | [INC-03](../runbooks/INC-03_datos_tardios.md) |
| INC-04 | credencial rotada | `bash scripts/chaos/inc04_rotate_eventhubs_key.sh` | [INC-04](../runbooks/INC-04_credencial_event_hubs_rotada.md) |
| INC-05 | cantidades negativas | `python -m andes_gen pos --minutes 2 --chaos negative` | [INC-05](../runbooks/INC-05_cantidades_negativas.md) |
| INC-06 | Azure SQL pausada | `bash scripts/chaos/inc06_pause_sql.sh` | [INC-06](../runbooks/INC-06_azure_sql_pausada_o_sin_cuota.md) |

## Ejemplo completo ya ejecutado: INC-05 en dev local
Capturas reales en el capítulo 03: el DAG falla en `chequeo_cuarentena` con 5.430 filas apartadas, gold queda intacto. Pasos siguientes según el runbook: agrupar por `pos_id` → ticket a Soporte de Tiendas → remediación aprobada por Finanzas.

## Guion sugerido para el video (incidente en vivo)
1. Dashboard OK → 2. `inc04_rotate_eventhubs_key.sh` → 3. Airflow en rojo + alerta → 4. Preguntarle al agente *"¿qué falló?"* → 5. Diagnóstico con el runbook → 6. Actualizar Key Vault → 7. Re-ejecutar: el checkpoint retoma sin perder ventas → 8. Mostrar que `count(*) = count(DISTINCT event_id)`.

---
## Simulacros reales en producción (5-dic-2026)

| Incidente | Qué se hizo | Evidencia |
|---|---|---|
| **INC-04** credencial rotada | Clave regenerada desde el portal → Airflow rojo → el agente IA lo diagnostica → secreto nuevo en Key Vault → recupera sin redeploy ni pérdida | ![](../gifs/inc04_credencial_rotada.gif) · `REGISTRO_ACCIONES.md` A-010 · P-29 |
| **INC-01 v2** el proveedor manda `pvp` | Cuarentena (28 filas, 0 perdidas) → diagnóstico en SQL Editor → test rojo → alias → 8/8 verdes → deploy prod → reproceso | ![](../gifs/inc01_proveedor_cambia_columna.gif) · A-011 · P-30 |

Lo más valioso de los simulacros fue lo que **no** estaba previsto: un runbook con una variable mal escrita (P-29), un bug propio en el generador (P-30) y que tanto Airflow como la UI de Databricks esconden el error real detrás de *"unexpected error"*.
