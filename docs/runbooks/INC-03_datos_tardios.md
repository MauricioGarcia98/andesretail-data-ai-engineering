# INC-03 · Ventas que llegan tarde (tienda sin internet)

| Campo | Valor |
|---|---|
| Severidad | SEV-3 |
| Cómo provocarlo | `python -m andes_gen pos --minutes 2 --chaos late` (eventos con `event_ts` 6 horas atrás) |
| Detecta | diferencia entre el reporte de ayer a las 8:00 y el de hoy; la venta "cambia" sola |

## 1. Síntoma
*"Ayer el dashboard decía $10,2M para Neuquén y hoy dice $11,0M para el mismo día. ¿Cuál es el bueno?"*

## 2. Impacto
Confianza en los números. No hay pérdida de datos.

## 3. Diagnóstico
```sql
SELECT store_id, sale_date, count(*) lineas,
       avg(unix_timestamp(ingest_ts) - unix_timestamp(event_ts))/3600 horas_demora
FROM andes_prod.silver.pos_sales_lines
WHERE ingest_ts >= current_date() GROUP BY 1,2 HAVING horas_demora > 1 ORDER BY 4 DESC;
```

## 4. Causa raíz
La tienda perdió conectividad; el POS guardó los tickets y los envió al reconectar. `event_ts` (cuándo pasó) ≠ `ingest_ts` (cuándo llegó).

## 5. Solución (de diseño, ya implementada)
- Todo se agrupa por `event_ts`/`sale_date`, **nunca** por hora de llegada.
- `fct_sales` incremental con **lookback de 3 días** (`var('lookback_days')`): cada corrida recalcula los últimos 3 días con MERGE.
- El watermark del dedup (2 h) NO descarta eventos tardíos: solo limita la memoria del estado. Un tardío de 6 h se escribe igual (podría duplicar si además se reenvía → lo frena el MERGE por `event_id`).

## 6. Reproducir
DAG `andes_local_demo` con `chaos=late` → verificar que los totales por `sale_date` se corrigen en la corrida siguiente.

## 7. Prevención y comunicación
Etiqueta en el dashboard: *"Los últimos 3 días pueden ajustarse por ventas en tránsito"*. Lo que se acuerda con negocio es tan importante como el código.
