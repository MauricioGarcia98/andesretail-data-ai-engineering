# INC-05 · Ventas con cantidad negativa y precio 0 (bug de firmware del POS)

| Campo | Valor |
|---|---|
| Severidad | SEV-2 |
| Cómo provocarlo | Local: DAG `andes_local_demo` con `chaos=negative` · Nube: `python -m andes_gen pos --minutes 2 --chaos negative` |
| Detecta | tarea `chequeo_cuarentena` en rojo (captura real en `docs/img/af_05_inc05_log.png`) |

## 1. Síntoma
Airflow: `filas en cuarentena: 5430 — venta_con_cantidad_no_positiva: 5430`.

## 2. Impacto
Si esas filas hubieran pasado, la venta neta bajaría (cantidades negativas restan) y el margen sería absurdo.

## 3. Diagnóstico
```sql
SELECT pos_id, dq_reason, count(*) FROM andes_prod.silver.pos_quarantine
WHERE ingest_ts >= current_date() GROUP BY 1,2 ORDER BY 3 DESC;
```
Si se concentra en pocos `pos_id` → problema de esos equipos (firmware), no del pipeline.

## 4. Causa raíz
Actualización de firmware en un lote de POS que invierte el signo en ventas con promoción.

## 5. Solución
- Pipeline: no se toca; la regla de calidad hizo su trabajo (aislar sin perder).
- Negocio: ticket a Soporte de Tiendas con la lista de `pos_id` afectados.
- Datos: cuando el proveedor del POS confirma la corrección, se **reinyectan** las filas corregidas desde cuarentena (notebook de remediación con `abs(qty)` y precio de catálogo), con aprobación de Finanzas.

## 6. Prevención
Test `assert_no_negative_sales` en gold (segunda red) + alerta por volumen de cuarentena > 0,5% del día.
