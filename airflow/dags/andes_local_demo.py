"""DAG andes_local_demo — el pipeline completo SIN nube (para aprender y para CI).

generar_y_procesar (PySpark local → silver Parquet) → dbt_build (DuckDB) → chequeo_calidad

Parámetro `chaos` (duplicates / negative / late) para reproducir incidentes en "dev local"
antes de tocar Azure: es el paso "reproducir en desarrollo" de cada runbook.
"""
from __future__ import annotations

import os
from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import Param, dag

REPO = os.environ.get("ANDES_REPO", "/opt/airflow/repo")
PY = os.environ.get("ANDES_PYTHON", "python")
DBT = os.environ.get("ANDES_DBT", "dbt")


@dag(
    dag_id="andes_local_demo",
    schedule=None,
    start_date=pendulum.datetime(2026, 12, 1, tz="America/Argentina/Buenos_Aires"),
    catchup=False,
    tags=["andesretail", "local", "demo"],
    params={"chaos": Param("", type="string", enum=["", "duplicates", "negative", "late"]),
            "days": Param(14, type="integer")},
    default_args={"retries": 0, "execution_timeout": timedelta(minutes=20)},
    doc_md=__doc__,
)
def andes_local_demo():
    generar = BashOperator(
        task_id="generar_y_procesar_silver",
        cwd=REPO,
        bash_command=(f"{PY} scripts/local_pipeline.py --days {{{{ params.days }}}} --out _local "
                      "{% if params.chaos %}--chaos {{ params.chaos }}{% endif %}"),
    )
    dbt_build = BashOperator(
        task_id="dbt_build_gold",
        cwd=f"{REPO}/dbt/andes_dbt",
        env={"DBT_PROFILES_DIR": ".", "ANDES_LOCAL_SILVER": f"{REPO}/_local/silver", "ANDES_DUCKDB": f"{REPO}/_local/andes.duckdb"},
        append_env=True,
        bash_command=f"{DBT} build --target local --full-refresh",
    )
    calidad = BashOperator(
        task_id="chequeo_cuarentena",
        cwd=REPO,
        bash_command=f"{PY} scripts/check_quarantine.py",
    )
    generar >> dbt_build >> calidad


andes_local_demo()
