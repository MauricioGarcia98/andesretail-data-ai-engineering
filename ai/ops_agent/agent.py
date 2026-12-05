"""Agente de operaciones de datos de AndesRetail.

Responde en lenguaje natural preguntas del equipo y de negocio:
  "¿Qué corrió anoche y qué falló?"  ·  "¿Por qué el dashboard de ventas está viejo?"
  "¿Cómo se arregla el error de autenticación de Event Hubs?"

LLM: endpoint de Model Serving de Databricks (API compatible con OpenAI) → pago por token, sin
servidores propios. Cambiás de modelo con ANDES_LLM_MODEL sin tocar código.

Uso:
    python -m ops_agent.agent "¿qué falló en las últimas 24 horas?"
"""
from __future__ import annotations

import json
import os
import sys

from .tools import TOOL_SCHEMAS, Backend, make_tools

SYSTEM = """Sos el asistente de operaciones del equipo de datos de AndesRetail.
Reglas:
1. Respondé SOLO con datos obtenidos de las herramientas. Si no hay datos, decilo.
2. Para cada falla: qué job, cuándo, mensaje de error resumido, impacto probable y próximo paso
   (citá el runbook si existe).
3. Español rioplatense, claro y corto. Nunca inventes run_ids, horarios ni causas.
4. Si la pregunta no es sobre operaciones de datos, decí que solo respondés sobre operaciones de datos.
5. Para buscar un runbook usá un fragmento del MENSAJE DE ERROR (ej. "SaslAuthentication",
   "40613", "precio_nulo"), no el nombre del job. Citá un runbook SOLO si su síntoma contiene ese
   error; si no, decí "error sin runbook: abrir incidente nuevo" (nunca adivines la causa).
6. Para "qué corrió", usá runs_summary además de failed_runs."""

MAX_STEPS = 6  # límite de vueltas: evita loops infinitos (y facturas infinitas)


def build_client():
    from openai import OpenAI

    host = os.environ["DATABRICKS_HOST"].rstrip("/")
    return OpenAI(api_key=os.environ["DATABRICKS_TOKEN"], base_url=f"{host}/serving-endpoints")


def ask(question: str, client=None, tools=None, model: str | None = None) -> dict:
    client = client or build_client()
    tools = tools or make_tools(Backend())
    model = model or os.environ.get("ANDES_LLM_MODEL", "databricks-meta-llama-3-3-70b-instruct")
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    trace = []
    for _ in range(MAX_STEPS):
        resp = client.chat.completions.create(model=model, messages=messages, tools=TOOL_SCHEMAS, temperature=0)
        msg = resp.choices[0].message
        if not msg.tool_calls:
            return {"answer": msg.content, "tools_used": trace}
        messages.append({"role": "assistant", "content": msg.content or "",
                         "tool_calls": [tc.model_dump() if hasattr(tc, "model_dump") else tc for tc in msg.tool_calls]})
        for tc in msg.tool_calls:
            name, args = tc.function.name, json.loads(tc.function.arguments or "{}")
            result = tools[name](**args) if name in tools else f"herramienta desconocida: {name}"
            trace.append({"tool": name, "args": args})
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "content": json.dumps(result, default=str, ensure_ascii=False)[:6000]})
    return {"answer": "No pude terminar el análisis dentro del límite de pasos.", "tools_used": trace}


if __name__ == "__main__":
    out = ask(" ".join(sys.argv[1:]) or "¿Qué corrió y qué falló en las últimas 24 horas?")
    print(out["answer"])
    print("\n[herramientas usadas]", out["tools_used"])
