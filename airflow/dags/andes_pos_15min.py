"""DAG andes_pos_15min — ventas POS cada 15 minutos (Event Hubs → bronze → silver).

Por qué Airflow dispara Databricks en vez de usar el scheduler de Databricks:
  AndesRetail tiene procesos fuera de Databricks (dbt, chequeos de Azure SQL, avisos). Un solo
  orquestador = un solo lugar para ver dependencias, reintentos, SLAs y la historia de corridas.

Conceptos clave para entrevista:
  - catchup=False: si Airflow estuvo apagado 3 horas, NO lanza 12 corridas atrasadas. El job de
    streaming ya procesa todo lo pendiente gracias al checkpoint, así que correr una vez alcanza.
  - max_active_runs=1: dos corridas simultáneas pelearían por el mismo checkpoint.
  - deferrable=True: mientras Databricks trabaja, la tarea "duerme" en el triggerer y no ocupa
    un worker de Airflow (importante en una VM chica).
"""
from __future__ import annotations

from datetime import timedelta

import pendulum
from airflow.providers.databricks.operators.databricks import DatabricksRunNowOperator
from airflow.sdk import dag
from andes_callbacks import notify_failure

default_args = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
    "on_failure_callback": notify_failure,
    "execution_timeout": timedelta(minutes=12),   # si tarda más de 12 min, se pisa con la próxima
}


@dag(
    dag_id="andes_pos_15min",
    schedule="*/15 8-23 * * *",           # horario comercial: de noche las tiendas no venden
    start_date=pendulum.datetime(2026, 12, 1, tz="America/Argentina/Buenos_Aires"),  # sin tz, el cron es UTC (3 h de diferencia)
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["andesretail", "streaming", "databricks"],
    doc_md=__doc__,
)
def andes_pos_15min():
    DatabricksRunNowOperator(
        task_id="run_streaming_job",
        databricks_conn_id="databricks_default",
        job_name="andes_streaming_15min",
        job_parameters={"catalog": "{{ var.value.get('andes_catalog', 'andes_prod') }}"},
        deferrable=True,
    )


andes_pos_15min()
