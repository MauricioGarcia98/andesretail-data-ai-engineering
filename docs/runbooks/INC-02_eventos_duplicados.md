# INC-02 · Ventas duplicadas por reintentos del POS

| Campo | Valor |
|---|---|
| Severidad | SEV-1 si llega al reporte de ventas (números de Dirección inflados) |
| Cómo provocarlo | `python -m andes_gen pos --minutes 2 --chaos duplicates` (30% de eventos reenviados con el mismo `event_id`) |
| Detecta | test dbt `unique_fct_sales_sale_line_id` (si algún duplicado escapa) / comparación con cierre de caja |

## 1. Síntoma
Ticket de Finanzas: *"La venta de ayer de la tienda T012 en el dashboard es 18% mayor que el cierre de caja"*.

## 2. Impacto
Venta sobreestimada en las tiendas afectadas; comisiones y reposición calculadas sobre números falsos.

## 3. Diagnóstico
1. ¿Hay `event_id` repetidos en bronze? (bronze guarda TODO, por diseño)
   ```sql
   SELECT event_id, count(*) c FROM (
     SELECT get_json_object(value,'$.event_id') event_id FROM andes_prod.bronze.pos_events_raw
     WHERE ingest_ts >= current_date() - 1) GROUP BY 1 HAVING c > 1 LIMIT 20;
   ```
2. ¿Llegaron a silver? `SELECT event_id, count(*) FROM andes_prod.silver.pos_sales_lines GROUP BY 1 HAVING count(*) > 1;`
   - 0 filas → el dedup funcionó; el problema está en otro lado (¿doble carga en dbt?).
   - >0 filas → el duplicado llegó fuera de la ventana de 2 h del watermark, o hubo un reproceso sin MERGE.

## 4. Causa raíz
Kafka/Event Hubs garantiza entrega **al menos una vez**. Si el POS no recibe el ACK (corte de red), reenvía. Es comportamiento esperado: el pipeline TIENE que ser idempotente.

## 5. Solución
- Capa 1 (streaming): `dropDuplicatesWithinWatermark(["event_id"])` con watermark de 2 h.
- Capa 2 (escritura): `MERGE ... WHEN NOT MATCHED THEN INSERT` por `event_id` en silver.
- Capa 3 (gold): `unique_key='sale_line_id'` en dbt + test `unique`.
Limpieza puntual si ya entró: `DELETE` de duplicados en silver con `ROW_NUMBER()` y `dbt build --full-refresh -s fct_sales+`.

## 6. Reproducir en dev → test → prod
`pytest -k duplicados` · DAG `andes_local_demo` con `chaos=duplicates` (debe quedar verde: el dedup los elimina). Cambios por PR.

## 7. Prevención
Defensa en profundidad (3 capas) + reconciliación diaria contra el cierre de caja (test `assert_reconciliacion_finanzas`).

## 8. 🎤 En la entrevista
*"¿Exactly-once en Kafka?"* → El productor de Event Hubs no soporta idempotencia; logramos efecto exactly-once **de punta a punta** con checkpoints + escritura idempotente (MERGE por llave natural).
