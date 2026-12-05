"""Destinos ("sinks") del generador: Kafka/Event Hubs, base SQL y archivos (local o ADLS).

Por qué un mismo código sirve local y en Azure:
    Toda la configuración sale de variables de entorno (.env). Local apuntás a Redpanda (Kafka
    liviano) y a SQL Server en Docker; en Azure apuntás a Event Hubs y Azure SQL. El código no
    cambia, solo la configuración. Esto es "12-factor config" y es como se trabaja en empresas:
    el mismo artefacto viaja de dev a prod.
"""
from __future__ import annotations

import csv
import io
import json
import logging
import os
from pathlib import Path

log = logging.getLogger("andes_gen")


# ---------------------------------------------------------------- Kafka / Event Hubs
class KafkaSink:
    """Productor Kafka. Con Event Hubs se usa el protocolo Kafka sobre SASL_SSL (puerto 9093).

    Event Hubs no tiene usuario/clave de Kafka: el usuario es literalmente "$ConnectionString" y
    la clave es la connection string del namespace. Es el error #1 de todo el mundo.
    """

    def __init__(self):
        self.topic = os.environ.get("KAFKA_TOPIC_POS", "pos-sales")
        self.errors = 0
        # Modo sin broker (CI / tests): KAFKA_BOOTSTRAP=file://carpeta escribe JSONL con el mismo
        # formato que leería el consumidor. Así los tests no necesitan Kafka ni internet.
        bootstrap = os.environ.get("KAFKA_BOOTSTRAP", "localhost:19092")
        if bootstrap.startswith("file://"):
            self.p, self.out_dir = None, Path(bootstrap[7:])
            self.out_dir.mkdir(parents=True, exist_ok=True)
            return
        from confluent_kafka import Producer

        conf = {
            "bootstrap.servers": os.environ.get("KAFKA_BOOTSTRAP", "localhost:19092"),
            "client.id": "andes-pos-simulator",
            "acks": "all",                    # no confirmar hasta que el broker lo guardó
            "enable.idempotence": False,      # Event Hubs no soporta el productor idempotente
            "linger.ms": 50,                  # junta mensajes 50 ms → menos requests, más throughput
            "compression.type": "none",
            "retries": 5,                     # los reintentos son la fuente de duplicados (INC-02)
        }
        if os.environ.get("KAFKA_SASL_PASSWORD"):
            conf.update({
                "security.protocol": "SASL_SSL",
                "sasl.mechanism": "PLAIN",
                "sasl.username": os.environ.get("KAFKA_SASL_USERNAME", "$ConnectionString"),
                "sasl.password": os.environ["KAFKA_SASL_PASSWORD"],
            })
        self.p = Producer(conf)

    def _cb(self, err, _msg):
        if err:
            self.errors += 1
            log.error("Kafka delivery error: %s", err)

    def send(self, events: list[dict]):
        if self.p is None:
            import time as _t
            f = self.out_dir / f"{self.topic}-{int(_t.time() * 1000)}.jsonl"
            f.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in events), encoding="utf-8")
            return
        for e in events:
            # La KEY = store_id: todos los eventos de una tienda caen en la misma partición y
            # se mantiene el orden por tienda (Kafka solo garantiza orden dentro de una partición).
            self.p.produce(self.topic, key=e["store_id"], value=json.dumps(e, ensure_ascii=False), callback=self._cb)
            self.p.poll(0)
        self.p.flush(10)


# ---------------------------------------------------------------- SQL (Azure SQL / SQL Server)
DDL = """
IF OBJECT_ID('dbo.customers') IS NULL
CREATE TABLE dbo.customers (
  customer_id VARCHAR(10) PRIMARY KEY, nombre NVARCHAR(120), email VARCHAR(160), provincia NVARCHAR(60),
  fecha_alta DATE, segmento VARCHAR(20), updated_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME());
IF OBJECT_ID('dbo.orders') IS NULL
CREATE TABLE dbo.orders (
  order_id VARCHAR(36) PRIMARY KEY, customer_id VARCHAR(10), status VARCHAR(20), total DECIMAL(14,2),
  created_at DATETIME2 NOT NULL, updated_at DATETIME2 NOT NULL);
IF OBJECT_ID('dbo.order_items') IS NULL
CREATE TABLE dbo.order_items (
  order_id VARCHAR(36), line_no INT, sku VARCHAR(10), qty INT, unit_price DECIMAL(14,2),
  PRIMARY KEY (order_id, line_no));
IF OBJECT_ID('dbo.reviews') IS NULL
CREATE TABLE dbo.reviews (
  review_id INT IDENTITY PRIMARY KEY, order_id VARCHAR(36), rating INT, comentario NVARCHAR(400),
  created_at DATETIME2 NOT NULL);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_orders_updated_at')
CREATE INDEX ix_orders_updated_at ON dbo.orders(updated_at);
"""
# El índice por updated_at no es decorativo: la ingesta incremental filtra por esa columna
# (WHERE updated_at > :watermark). Sin índice, cada carga hace un full scan y consume los
# vCore-seconds gratis de Azure SQL mucho más rápido (ver INC-06).


class SqlSink:
    def __init__(self):
        from sqlalchemy import create_engine

        url = os.environ.get("SQL_URL", "mssql+pymssql://sa:Andes_Local_2026!@localhost:1433/master")
        self.engine = create_engine(url, pool_pre_ping=True)
        self._wait_until_online()

    def _wait_until_online(self, attempts: int = 6, wait_s: int = 20):
        """Azure SQL serverless se auto-pausa; la primera conexión la "despierta" y falla con
        error 40613 ("not currently available") durante ~1 minuto (INC-06). Reintentamos con espera
        en vez de fallar: es un error TRANSITORIO. Un error permanente (clave mala) falla igual."""
        import time

        from sqlalchemy import text
        from sqlalchemy.exc import OperationalError

        for i in range(1, attempts + 1):
            try:
                with self.engine.connect() as c:
                    c.execute(text("SELECT 1"))
                return
            except OperationalError as e:
                if "40613" not in str(e) or i == attempts:
                    raise
                log.warning("Azure SQL despertando (intento %d/%d), espero %ds...", i, attempts, wait_s)
                time.sleep(wait_s)

    def init_schema(self):
        from sqlalchemy import text

        with self.engine.begin() as c:
            for stmt in [s for s in DDL.split(";") if s.strip()]:
                c.execute(text(stmt))

    def load_customers(self, customers: list[dict]):
        from sqlalchemy import text

        with self.engine.begin() as c:
            if c.execute(text("SELECT COUNT(*) FROM dbo.customers")).scalar():
                return
        # Inserción en LOTES de 300 filas por sentencia (P-16): de a una fila, 20.000 clientes contra
        # una base en otra región = 20.000 viajes de red (~20 min). En lotes: ~70 viajes (segundos).
        # 300 filas × 6 columnas = 1.800 parámetros (SQL Server permite hasta 2.100 por sentencia).
        cols = ["customer_id", "nombre", "email", "provincia", "fecha_alta", "segmento"]
        for i in range(0, len(customers), 300):
            chunk = customers[i:i + 300]
            values = ", ".join(f"({', '.join(f':{col}_{j}' for col in cols)})" for j in range(len(chunk)))
            params = {f"{col}_{j}": row[col] for j, row in enumerate(chunk) for col in cols}
            with self.engine.begin() as c:
                c.execute(text(f"INSERT INTO dbo.customers ({', '.join(cols)}) VALUES {values}"), params)
            log.info("clientes cargados: %d/%d", min(i + 300, len(customers)), len(customers))

    def insert_orders(self, orders: list[dict]):
        from sqlalchemy import text

        with self.engine.begin() as c:
            for o in orders:
                c.execute(text("INSERT INTO dbo.orders VALUES (:order_id,:customer_id,:status,:total,:created_at,:updated_at)"),
                          {k: o[k] for k in ["order_id", "customer_id", "status", "total", "created_at", "updated_at"]})
                c.execute(text("INSERT INTO dbo.order_items VALUES (:order_id,:line_no,:sku,:qty,:unit_price)"),
                          [{"order_id": o["order_id"], "line_no": i, **it} for i, it in enumerate(o["items"], 1)])

    def advance_orders(self, rnd, now, review_texts: dict):
        """Avanza el estado de pedidos abiertos: así `updated_at` cambia y la carga incremental
        tiene que capturar MODIFICACIONES, no solo altas (el error clásico es leer solo created_at)."""
        from sqlalchemy import text

        flow = {"created": "paid", "paid": "shipped", "shipped": "delivered"}
        with self.engine.begin() as c:
            rows = c.execute(text("SELECT TOP 300 order_id, status FROM dbo.orders WHERE status <> 'delivered' "
                                  "AND status <> 'cancelled' ORDER BY NEWID()")).fetchall()
            for oid, st in rows:
                new = "cancelled" if (st == "created" and rnd.random() < 0.05) else flow[st]
                c.execute(text("UPDATE dbo.orders SET status=:s, updated_at=:u WHERE order_id=:o"),
                          {"s": new, "u": now, "o": oid})
                if new == "delivered" and rnd.random() < 0.3:
                    rating = rnd.choices([5, 4, 3, 2, 1], weights=[40, 30, 15, 8, 7])[0]
                    c.execute(text("INSERT INTO dbo.reviews (order_id,rating,comentario,created_at) VALUES (:o,:r,:t,:u)"),
                              {"o": oid, "r": rating, "t": rnd.choice(review_texts[rating]), "u": now})


# ---------------------------------------------------------------- Archivos (local o ADLS Gen2)
class FileSink:
    """Escribe archivos en una carpeta local o en ADLS Gen2 (contenedor `landing`).

    Proveedores y WMS mandan ARCHIVOS, no eventos: es la forma más común de integración B2B.
    """

    def __init__(self):
        self.account_url = os.environ.get("ADLS_ACCOUNT_URL")       # https://<cuenta>.dfs.core.windows.net
        self.container = os.environ.get("ADLS_CONTAINER", "landing")
        self.local_root = Path(os.environ.get("LOCAL_LANDING", "./_landing"))
        self._fs = None
        if self.account_url:
            from azure.identity import DefaultAzureCredential
            from azure.storage.filedatalake import DataLakeServiceClient

            # DefaultAzureCredential: usa `az login` en tu Codespace o una identidad administrada
            # en Azure. Cero claves en el código.
            svc = DataLakeServiceClient(self.account_url, credential=DefaultAzureCredential())
            self._fs = svc.get_file_system_client(self.container)

    def write(self, path: str, content: str):
        if self._fs:
            self._fs.get_file_client(path).upload_data(content.encode("utf-8"), overwrite=True)
        else:
            f = self.local_root / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(content, encoding="utf-8")
        log.info("archivo escrito: %s", path)

    def write_csv(self, path: str, rows: list[dict]):
        if not rows:
            return
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
        self.write(path, buf.getvalue())

    def write_jsonl(self, path: str, rows: list[dict]):
        self.write(path, "\n".join(json.dumps(r, ensure_ascii=False, default=str) for r in rows))
