# 03 · Pipeline local completo: PySpark + dbt + Airflow (sin gastar un peso)

## Por qué empezar local
En una empresa nadie prueba directamente en producción. Acá tu "dev local" es el Codespace: corrés **exactamente las mismas funciones** que usará Databricks (`databricks/lib/andes_transforms`), pero con PySpark local y dbt sobre DuckDB. Si algo falla acá, falla gratis.

```
generador ──► bronze (JSON como en Kafka) ──► silver (Parquet) ──► dbt build (DuckDB) ──► gold
                       andes_transforms.pos        scripts/local_pipeline.py      dbt/andes_dbt
```

## Paso 1 · Tests unitarios
```bash
pytest -q
```
Salida real:
```
...........                                                  [100%]
11 passed in 11.94s
```
**Qué prueban:** parseo y montos, deduplicación (INC-02), cuarentena de negativos (INC-05), JSON corrupto que no rompe el stream, schema drift del proveedor (INC-01), watermark con solapamiento, y el loop del agente de IA. Cada incidente tiene su test: si alguien "simplifica" el código y reintroduce el bug, CI lo frena.

## Paso 2 · Generar 14 días de historia y procesar hasta silver
```bash
python scripts/local_pipeline.py --days 14 --out _local
```
Salida real:
```
Generados 21699 eventos POS (chaos=None)
  silver.pos_sales_lines           21699 filas
  silver.pos_quarantine                0 filas
  silver.orders                     1349 filas
  silver.order_items                7570 filas
  silver.customers                  5000 filas
  silver.reviews                     311 filas
  silver.supplier_prices            2086 filas
  silver.stock_daily               33600 filas
  silver.stores                       40 filas
  silver.products                    149 filas
```

💥 **Error común:** `PySparkValueError: [CANNOT_DETERMINE_TYPE] Some of types cannot be determined after inferring` → una columna tiene **solo** valores `None` y Spark no puede adivinar su tipo. Nos pasó con `shipping_province`: se eliminó del generador. Solución general: pasar un schema explícito al `createDataFrame`.

## Paso 3 · dbt: de silver a gold
```bash
cd dbt/andes_dbt
export DBT_PROFILES_DIR=.
dbt build --target local
```
Salida real (resumida):
```
OK created sql incremental model gold.fct_sales
PASS unique_fct_sales_sale_line_id
PASS assert_no_negative_sales
OK created sql table model gold.stock_alerts
PASS assert_reconciliacion_finanzas
Done. PASS=27 WARN=0 ERROR=0 SKIP=0 NO-OP=1 TOTAL=28
```
**Qué hizo `dbt build`:** construyó cada modelo en orden de dependencias y corrió sus tests inmediatamente después. Si `fct_sales` hubiera fallado su test `unique`, `agg_daily_sales` y `stock_alerts` **no** se construían (no se propaga un dato malo).

**Cómo corre lo mismo en DuckDB y en Databricks:** la macro `silver('tabla')` (en `macros/silver.sql`) devuelve `read_parquet(...)` en local y `andes_prod.silver.tabla` en Databricks. Los modelos usan SQL estándar y macros multi-base (`dbt.dateadd`).

💥 **Error común:** `cast(x as varchar)` funciona en DuckDB pero **falla en Databricks** (Spark exige longitud). Usamos `cast(x as string)`, válido en ambos.
💥 **Error común:** warning `MissingArgumentsPropertyInGenericTestDeprecation` → en dbt ≥1.10 los argumentos de tests genéricos van bajo `arguments:` (ya corregido en `_marts.yml`).

### Documentación y linaje
```bash
dbt docs generate --target local --static     # genera target/static_index.html
```
📸 Captura real — modelo `fct_sales` en dbt docs:
![dbt docs](../img/dbt_02_lineage_fct_sales.png)

## Paso 4 · Airflow local (orquestar lo anterior)
```bash
python -m venv .venv-airflow && source .venv-airflow/bin/activate
pip install "apache-airflow==3.1.7" apache-airflow-providers-databricks \
  --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.1.7/constraints-3.12.txt
export AIRFLOW_HOME=~/airflow AIRFLOW__CORE__DAGS_FOLDER=$PWD/airflow/dags AIRFLOW__CORE__LOAD_EXAMPLES=False
export ANDES_REPO=$PWD ANDES_PYTHON=$PWD/.venv/bin/python ANDES_DBT=$PWD/.venv/bin/dbt
export AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_ALL_ADMINS=True
airflow standalone
```
**Por qué el archivo de constraints:** Airflow tiene cientos de dependencias; el archivo fija versiones probadas juntas. Sin él, pip puede instalar combinaciones que rompen al arrancar.

Abrí el puerto **8080** (pestaña Ports).

📸 Captura real — lista de DAGs:
![DAGs](../img/af_01_dags_list.png)

### Ejecutar el DAG de demo
En `andes_local_demo` → **Trigger** (podés elegir `chaos` y `days`):
![Trigger con parámetros](../img/af_07_trigger_params.png)

Corrida exitosa (las 3 tareas en verde):
![Run OK](../img/af_03_run_ok_graph.png)

Corrida con `chaos=negative` (**INC-05 reproducido en dev**): falla `chequeo_cuarentena` a propósito:
![Run INC-05](../img/af_04_run_inc05_failed.png)

Y el log explica por qué — 5.430 filas apartadas por `venta_con_cantidad_no_positiva`:
![Log INC-05](../img/af_05_inc05_log.png)

Fijate que `dbt_build_gold` quedó **verde**: los datos malos nunca llegaron a gold porque silver los apartó. La tarea roja es el aviso para que un humano investigue.

💥 **Error común (nos pasó):** la primera versión del chequeo fallaba con `No files found that match the pattern` cuando la cuarentena estaba vacía: **Spark no escribe archivos de datos si el DataFrame tiene 0 filas**. Solución: `scripts/check_quarantine.py` contempla ese caso.
💥 **Error común:** `ModuleNotFoundError: No module named 'andes_callbacks'` al validar DAGs con un script → el scheduler agrega la carpeta de DAGs al `sys.path`, tu script no. Ver `scripts/check_dags.py`.
💥 **Error común:** el DAG corre 3 horas antes/después de lo esperado → `start_date` sin zona horaria = cron en **UTC**. Usamos `pendulum.datetime(..., tz="America/Argentina/Buenos_Aires")`.

### El DAG de producción
`andes_daily` (se ejecuta contra Databricks en el capítulo 07):
![andes_daily](../img/af_06_daily_dag_graph.png)
