"""Funciones compartidas por los DAGs: alertas y chequeo de archivos en ADLS.

Este archivo no define DAGs (Airflow lo ignora como DAG porque no instancia ninguno).
"""
from __future__ import annotations

import json
import logging
import os
import urllib.request

log = logging.getLogger(__name__)


def notify_failure(context):
    """Alerta de falla. En el laboratorio manda a un webhook (Teams/Slack/Discord) si está
    configurado; si no, deja el log. Incluye lo que el de guardia necesita para empezar:
    qué falló, cuándo, intento número y link al log."""
    ti = context["task_instance"]
    msg = (f"🔴 AndesRetail | DAG {ti.dag_id} · tarea {ti.task_id} falló "
           f"(intento {ti.try_number}) · run {context.get('run_id')} · log: {ti.log_url}")
    log.error(msg)
    url = os.environ.get("ALERT_WEBHOOK_URL")
    if url:
        req = urllib.request.Request(url, data=json.dumps({"text": msg}).encode(), headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10)


def landing_has_file(prefix: str) -> bool:
    """True si existe al menos un archivo bajo landing/<prefix>. Usa la identidad administrada de
    la VM (DefaultAzureCredential): la VM tiene rol 'Storage Blob Data Reader', sin claves."""
    account = os.environ.get("ADLS_ACCOUNT_URL")
    if not account:  # modo local: carpeta
        root = os.environ.get("LOCAL_LANDING", "/opt/airflow/landing")
        path = os.path.join(root, prefix)
        return os.path.isdir(path) and bool(os.listdir(path))
    from azure.identity import DefaultAzureCredential
    from azure.storage.filedatalake import DataLakeServiceClient

    fs = DataLakeServiceClient(account, credential=DefaultAzureCredential()).get_file_system_client("landing")
    return any(True for _ in fs.get_paths(path=prefix.rstrip("/"), max_results=1))
