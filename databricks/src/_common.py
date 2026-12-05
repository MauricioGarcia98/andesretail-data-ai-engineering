# Databricks notebook source
# Utilidades compartidas por todos los jobs: parámetros, rutas y registro de corridas.
# Se importa con: %run ../_common   (o `from _common import *` cuando corre como archivo)
import os
import sys
import uuid
from datetime import UTC, datetime

# El bundle sube /lib junto al código; así importamos las funciones testeadas en CI.
for p in ["../../lib", "../lib", "lib"]:
    full = os.path.abspath(p)
    if os.path.isdir(full) and full not in sys.path:
        sys.path.append(full)


def param(name: str, default: str) -> str:
    """Lee un parámetro del job (widget). Default = valor para correr a mano en dev."""
    try:
        dbutils.widgets.text(name, default)  # noqa: F821 (dbutils existe en Databricks)
        return dbutils.widgets.get(name)  # noqa: F821
    except NameError:
        return os.environ.get(name.upper(), default)


CATALOG = param("catalog", "andes_dev")          # andes_dev / andes_prod: el aislamiento dev/prod
LANDING = param("landing_path", "abfss://landing@stadesretaildev.dfs.core.windows.net")
CHECKPOINTS = f"/Volumes/{CATALOG}/ops/checkpoints"   # checkpoints en un volumen de Unity Catalog
RUN_ID = str(uuid.uuid4())


def log_run(job: str, status: str, rows: int = 0, error: str | None = None, started: datetime | None = None):
    """Registra cada corrida en ops.pipeline_runs. Esta tabla es la "memoria" que consulta el
    agente de IA de operaciones y la que alimenta las alertas de frescura."""
    # Parámetros con nombre (:x) en vez de pegar texto en el SQL: el mensaje de error puede traer
    # comillas y romper el INSERT (o peor, inyectar SQL). Lección aplicable a cualquier base.
    spark.sql(
        f"INSERT INTO {CATALOG}.ops.pipeline_runs VALUES (:run_id, :job, :status, :rows, :error, :started, current_timestamp())",
        args={"run_id": RUN_ID, "job": job, "status": status, "rows": rows,
              "error": (error or "")[:900] or None, "started": started or datetime.now(UTC)},
    )


def rows_from(query) -> int:
    """Filas procesadas por un stream. En serverless (Spark Connect) el progreso puede traer
    numInputRows en None o venir como objeto en vez de dict (P-17): se normaliza acá."""
    total = 0
    for p in query.recentProgress or []:
        v = p.get("numInputRows") if isinstance(p, dict) else getattr(p, "numInputRows", None)
        total += int(v or 0)
    return total
