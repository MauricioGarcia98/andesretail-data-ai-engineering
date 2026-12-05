# 06 · Jobs de Databricks con Asset Bundles

## Qué es un bundle y por qué
`databricks/databricks.yml` + `resources/*.yml` describen los **jobs como código**. `bundle deploy` los crea/actualiza en el workspace. Alternativa descartada: crear jobs con clics → nadie sabe quién cambió qué, y no hay forma de recrear prod si alguien lo borra.

## Paso 1 · Configurar el CLI (en el Codespace)
```bash
curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/main/install.sh | sudo sh
databricks auth login --host $DATABRICKS_HOST      # abre el navegador para OAuth
```
Editá `databricks.yml`: reemplazá `adb-REEMPLAZAR` por tu host y los nombres de storage / Event Hubs / SQL por los de `.env.azure`.

## Paso 2 · Validar y desplegar a dev
```bash
cd databricks
databricks bundle validate -t dev
databricks bundle deploy -t dev
databricks bundle run -t dev andes_setup --params catalog=andes_dev
```
`mode: development` prefija los jobs con `[dev tu_usuario]` y pausa schedules: podés romper dev sin afectar a nadie.

💥 `Error: cannot resolve variable catalog` → falta el valor en el target. 💥 `PERMISSION_DENIED: User does not have CREATE SCHEMA on Catalog` → corré el paso 3 del capítulo 05.

## Paso 3 · Correr el pipeline a mano (antes de automatizar)
```bash
databricks bundle run -t dev andes_streaming_15min
databricks bundle run -t dev andes_daily_batch
```
Qué mirar en **Workflows → Job runs**: duración, filas, y el notebook de cada tarea.
```sql
SELECT job, status, rows_written, finished_at FROM andes_dev.ops.pipeline_runs ORDER BY finished_at DESC;
SELECT count(*), count(DISTINCT event_id) FROM andes_dev.silver.pos_sales_lines;   -- deben ser iguales
```
![Jobs desplegados en dev y prod](../img/f6_06_databricks_jobs_dev_y_prod.png)
*Jobs & Pipelines: el mismo bundle desplegado dos veces (prefijo `[dev ...]` y prod), con su historial de corridas.*
![Linaje automático de fct_sales](../img/f3_16_linaje_fct_sales.png)

💥 **Errores comunes del streaming desde Event Hubs**
| Mensaje | Causa | Solución |
|---|---|---|
| `No LoginModule found for org.apache.kafka...PlainLoginModule` | en Databricks Kafka está "sombreado" | usar `kafkashaded.org.apache.kafka...` (ya está así) |
| `TimeoutException: Timed out waiting for a node assignment` | puerto 9093 bloqueado / namespace mal escrito / tier Basic | revisar `eh_namespace` y que sea Standard |
| `SaslAuthenticationException` | connection string inválida o rotada | INC-04 |
| `Partition ... offset ... is out of range` | el checkpoint apunta a offsets que Event Hubs ya borró (retención) | `failOnDataLoss=false` + alerta; reprocesar desde bronze |
| `There are [2] sources in the checkpoint ...` | cambiaste la consulta y reusaste el checkpoint | nuevo checkpoint (y entender qué se reprocesa) |

💥 **JDBC a Azure SQL:** `Login timeout expired` en el primer intento = base pausada despertando (INC-06). El job reintenta solo.

## Paso 4 · dbt contra Databricks
```bash
cd dbt/andes_dbt
export DBT_PROFILES_DIR=. DATABRICKS_HOST DATABRICKS_TOKEN DATABRICKS_HTTP_PATH
dbt build --target dev
```
Ahora se construye también `review_sentiment` (habilitado solo en Databricks).
![Gold con 7 tablas](../img/f6_05_databricks_gold_7_tablas.png)
