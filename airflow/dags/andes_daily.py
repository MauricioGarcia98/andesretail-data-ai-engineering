"""DAG andes_daily — el proceso nocturno de AndesRetail.

    esperar_archivos ─┐
                      ├─> batch_databricks (bronze+silver) ─> dbt_source_freshness ─> dbt_build ─> resumen
    (Azure SQL vía job)┘

Decisiones y por qué:
  - Sensor de archivos con mode="reschedule": espera a que el WMS deje el stock del día sin
    ocupar un worker mientras espera (con mode="poke" ocuparía un slot horas).
  - dbt corre DENTRO de Airflow (BashOperator) contra un SQL Warehouse de Databricks: dbt solo
    manda SQL, el cómputo lo hace Databricks; la VM de Airflow no necesita potencia.
  - `dbt build` = run + test en orden de dependencias: si falla un test de un modelo, los modelos
    que dependen de él NO se construyen. Así un dato malo no llega al dashboard (patrón "circuit breaker").
  - SLA: si a las 07:30 el gold no está listo, Comercial ya abrió el dashboard → alerta.
"""
from __future__ import annotations

from datetime import timedelta

import pendulum
from airflow.providers.databricks.operators.databricks import DatabricksRunNowOperator
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.sensors.python import PythonSensor
from airflow.sdk import dag, task
from andes_callbacks import landing_has_file, notify_failure

DBT_DIR = "/opt/airflow/repo/dbt/andes_dbt"
DBT_ENV = {
    "DBT_PROFILES_DIR": DBT_DIR,
    "DATABRICKS_HOST": "{{ conn.databricks_default.host }}",
    "DATABRICKS_TOKEN": "{{ conn.databricks_default.password }}",
    "DATABRICKS_HTTP_PATH": "{{ var.value.databricks_http_path }}",
    # El repo está montado de solo lectura para el usuario airflow (uid 50000): dbt no podía crear
    # logs/ ni target/ y salía con código 2 SIN imprimir nada (P-26). Se escriben en /tmp.
    "DBT_LOG_PATH": "/tmp/dbt/logs",
    "DBT_TARGET_PATH": "/tmp/dbt/target",
}

default_args = {
    "owner": "data-engineering",
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
    "on_failure_callback": notify_failure,
}


@dag(
    dag_id="andes_daily",
    schedule="0 5 * * *",              # 05:00 ART: los archivos del WMS llegan ~04:00
    start_date=pendulum.datetime(2026, 12, 1, tz="America/Argentina/Buenos_Aires"),  # sin tz, el cron es UTC (3 h de diferencia)
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["andesretail", "batch", "dbt"],
    doc_md=__doc__,
)
def andes_daily():
    esperar = PythonSensor(
        task_id="esperar_stock_wms",
        python_callable=landing_has_file,
        # Airflow 3: en una corrida manual logical_date puede ser None y {{ ds }} no existe (P-24).
        # dag_run.run_after siempre existe. Ojo: usar dag_run.*: la variable suelta logical_date ni siquiera se define cuando es None.
        op_kwargs={"prefix": "wms/stock/{{ (dag_run.logical_date or dag_run.run_after) | ds }}/"},
        mode="reschedule",
        poke_interval=300,
        timeout=60 * 60 * 3,           # si a las 08:00 no llegó, falla y avisa (el WMS se cayó)
        soft_fail=False,
    )

    batch = DatabricksRunNowOperator(
        task_id="batch_databricks",
        job_name="andes_daily_batch",
        job_parameters={"catalog": "{{ var.value.get('andes_catalog', 'andes_prod') }}"},
        deferrable=True,
    )

    target = "{{ var.value.get('dbt_target', 'prod') }}"
    freshness = BashOperator(task_id="dbt_source_freshness", cwd=DBT_DIR, env=DBT_ENV, append_env=True,
                             bash_command=f"dbt source freshness --target {target}")
    build = BashOperator(task_id="dbt_build", cwd=DBT_DIR, env=DBT_ENV, append_env=True,
                         bash_command=f"dbt build --target {target} --exclude tag:skip_daily")

    @task
    def resumen(**ctx):
        dr = ctx["dag_run"]                       # P-24: ctx['ds'] no existe en corridas manuales
        dia = (dr.logical_date or dr.run_after).date()
        print(f"andes_daily OK para {dia} — gold listo para Comercial")

    esperar >> batch >> freshness >> build >> resumen()


andes_daily()
