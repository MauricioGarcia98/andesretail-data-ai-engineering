"""Herramientas del agente de operaciones. El LLM NO inventa: solo puede responder con lo que
devuelven estas funciones, que leen datos reales de operación.

Por qué un agente con herramientas y no "mandarle todas las tablas al LLM":
  - Costo: el LLM recibe 20 filas relevantes, no 2 millones.
  - Seguridad: las consultas son fijas y de solo lectura; el LLM no escribe SQL libre contra prod.
  - Trazabilidad: sabemos qué herramienta usó para cada respuesta (se puede auditar).
"""
from __future__ import annotations

import os
from pathlib import Path

RUNBOOKS = Path(__file__).resolve().parents[2] / "docs" / "runbooks"


class Backend:
    """Ejecuta SQL de solo lectura. Local = DuckDB (tests/demo); prod = Databricks SQL Warehouse."""

    def __init__(self, catalog: str | None = None):
        self.catalog = catalog or os.environ.get("ANDES_CATALOG", "andes_prod")
        self.mode = "databricks" if os.environ.get("DATABRICKS_HOST") else "local"
        if self.mode == "local":
            import duckdb

            self.con = duckdb.connect(os.environ.get("ANDES_OPS_DUCKDB", ":memory:"))
            self.prefix = ""
        else:
            from databricks import sql

            self.con = sql.connect(server_hostname=os.environ["DATABRICKS_HOST"].replace("https://", ""),
                                   http_path=os.environ["DATABRICKS_HTTP_PATH"],
                                   access_token=os.environ["DATABRICKS_TOKEN"])
            self.prefix = f"{self.catalog}."

    def query(self, sql: str) -> list[dict]:
        sql = sql.replace("{ops}", f"{self.prefix}ops").replace("{gold}", f"{self.prefix}gold")
        if self.mode == "local":
            rel = self.con.sql(sql)
            cols = rel.columns
            return [dict(zip(cols, r, strict=True)) for r in rel.fetchall()]
        with self.con.cursor() as c:
            c.execute(sql)
            cols = [d[0] for d in c.description]
            return [dict(zip(cols, r, strict=True)) for r in c.fetchall()]


def make_tools(db: Backend):
    def runs_summary(hours: int = 24) -> list[dict]:
        """Cantidad de corridas por job y estado en las últimas N horas."""
        return db.query(f"""select job, status, count(*) corridas, max(finished_at) ultima
                            from {{ops}}.pipeline_runs
                            where finished_at >= current_timestamp - interval '{int(hours)} hours'
                            group by 1, 2 order by 1, 2""")

    def failed_runs(hours: int = 24) -> list[dict]:
        """Corridas FALLIDAS con su mensaje de error (truncado)."""
        return db.query(f"""select run_id, job, finished_at, substr(error, 1, 400) error
                            from {{ops}}.pipeline_runs
                            where status = 'FAILED' and finished_at >= current_timestamp - interval '{int(hours)} hours'
                            order by finished_at desc limit 20""")

    def freshness() -> list[dict]:
        """Hace cuántos minutos corrió con éxito cada job (frescura de los datos)."""
        return db.query("""select job, max(finished_at) ultimo_exito,
                                  date_diff('minute', max(finished_at), current_timestamp) minutos
                           from {ops}.pipeline_runs where status = 'SUCCESS' group by 1 order by 3 desc""")

    def open_incidents() -> list[dict]:
        """Incidentes abiertos o en curso."""
        return db.query("""select incident_id, severity, title, status, runbook
                           from {ops}.incidents where status <> 'closed' order by opened_at desc""")

    def runbook(keyword: str) -> str:
        """Busca un runbook cuyo SÍNTOMA mencione el texto del error (no el nombre del job).

        v1 buscaba en todo el archivo: "bronze_pos_stream" aparecía en el runbook de credenciales y
        el agente diagnosticó una credencial rotada para un TypeError (P-21). Ahora solo cuenta
        la sección de síntoma/diagnóstico."""
        kw = keyword.lower()
        hits = []
        for f in sorted(RUNBOOKS.glob("*.md")):
            text = f.read_text(encoding="utf-8")
            sintoma = text.lower().split("## 4.")[0]  # título + tabla + síntoma + impacto + diagnóstico
            if kw in sintoma:
                hits.append(f"### {f.name}\n{text[:1500]}")
        return "\n\n".join(hits[:2]) or f"No hay runbook cuyo síntoma mencione '{keyword}'. Error sin runbook: abrir incidente nuevo."

    return {f.__name__: f for f in [runs_summary, failed_runs, freshness, open_incidents, runbook]}


TOOL_SCHEMAS = [
    {"type": "function", "function": {"name": "runs_summary", "description": "Resumen de corridas por job y estado",
                                      "parameters": {"type": "object", "properties": {"hours": {"type": "integer"}}}}},
    {"type": "function", "function": {"name": "failed_runs", "description": "Corridas fallidas con error",
                                      "parameters": {"type": "object", "properties": {"hours": {"type": "integer"}}}}},
    {"type": "function", "function": {"name": "freshness", "description": "Minutos desde el último éxito de cada job",
                                      "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "open_incidents", "description": "Incidentes abiertos",
                                      "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "runbook", "description": "Procedimiento del equipo para un error",
                                      "parameters": {"type": "object", "properties": {"keyword": {"type": "string"}},
                                                     "required": ["keyword"]}}},
]
