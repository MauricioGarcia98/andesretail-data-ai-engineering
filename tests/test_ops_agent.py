"""Tests del agente sin LLM real: un cliente falso decide qué herramienta llamar.

Se prueba lo que es NUESTRO código (herramientas, loop, límites), no el modelo. La calidad de
las respuestas del modelo se mide aparte con ai/eval_cases.json contra el endpoint real.
"""
import json
from types import SimpleNamespace as NS

import pytest
from ops_agent.agent import ask
from ops_agent.tools import Backend, make_tools


@pytest.fixture
def tools(monkeypatch):
    monkeypatch.delenv("DATABRICKS_HOST", raising=False)
    db = Backend()
    db.con.sql("create schema ops")
    db.con.sql("""create table ops.pipeline_runs as select * from (values
      ('r1','bronze_pos_stream','FAILED',0,'SaslAuthenticationException: Invalid SAS token', now() - interval 2 hour, now() - interval 2 hour),
      ('r2','silver_pos','SUCCESS',1200,null, now() - interval 1 hour, now() - interval 1 hour),
      ('r3','bronze_pos_stream','SUCCESS',900,null, now() - interval 30 day, now() - interval 30 day))
      t(run_id, job, status, rows_written, error, started_at, finished_at)""")
    db.con.sql("create table ops.incidents (incident_id varchar, opened_at timestamp, severity varchar, title varchar, status varchar, runbook varchar)")
    return make_tools(db)


def test_failed_runs_trae_el_error_real(tools):
    rows = tools["failed_runs"](hours=24)
    assert len(rows) == 1 and "SaslAuthentication" in rows[0]["error"]


def test_freshness_detecta_job_viejo(tools):
    f = {r["job"]: r["minutos"] for r in tools["freshness"]()}
    assert f["bronze_pos_stream"] > 60 * 24 * 29  # último éxito hace 30 días → dato viejo


def test_runbook_encuentra_procedimiento(tools):
    assert "INC-04" in tools["runbook"]("SaslAuthentication")


class FakeClient:
    """Primero pide failed_runs, después responde con lo que recibió."""

    def __init__(self):
        self.calls = 0
        self.chat = NS(completions=NS(create=self.create))

    def create(self, **kw):
        self.calls += 1
        if self.calls == 1:
            tc = NS(id="1", function=NS(name="failed_runs", arguments=json.dumps({"hours": 24})),
                    model_dump=lambda: {"id": "1", "type": "function", "function": {"name": "failed_runs", "arguments": "{}"}})
            return NS(choices=[NS(message=NS(content=None, tool_calls=[tc]))])
        last = kw["messages"][-1]["content"]
        return NS(choices=[NS(message=NS(content=f"Falló bronze_pos_stream: {last[:80]}", tool_calls=None))])


def test_loop_del_agente_usa_herramientas(tools):
    out = ask("¿qué falló?", client=FakeClient(), tools=tools, model="fake")
    assert out["tools_used"][0]["tool"] == "failed_runs"
    assert "bronze_pos_stream" in out["answer"]
