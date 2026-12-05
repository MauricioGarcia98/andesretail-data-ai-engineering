# Databricks notebook source
# MAGIC %md
# MAGIC # Silver · Ventas POS limpias y deduplicadas
# MAGIC bronze.pos_events_raw → parse → dedup (INC-02) → calidad (INC-05) → silver.pos_sales_lines / silver.pos_quarantine
# MAGIC
# MAGIC Se usa `foreachBatch` porque necesitamos escribir en DOS tablas (válidos y cuarentena) desde el mismo
# MAGIC micro-batch, y hacer un MERGE por event_id para que un reproceso no duplique (idempotencia).

# COMMAND ----------
# MAGIC %run ../_common

# COMMAND ----------
from datetime import UTC, datetime

from andes_transforms.pos import dedup_stream, parse_pos, split_valid

started = datetime.now(UTC)
TARGET, QUAR = f"{CATALOG}.silver.pos_sales_lines", f"{CATALOG}.silver.pos_quarantine"

spark.sql(f"""CREATE TABLE IF NOT EXISTS {TARGET} (
  event_id STRING, event_type STRING, store_id STRING, pos_id STRING, ticket_id STRING, line_no INT,
  sku STRING, qty INT, unit_price DOUBLE, discount_pct DOUBLE, payment_method STRING, customer_id STRING,
  event_ts TIMESTAMP, sent_ts TIMESTAMP, schema_version INT, sale_date DATE, gross_amount DOUBLE,
  net_amount DOUBLE, ingest_ts TIMESTAMP) CLUSTER BY (sale_date, store_id)""")
# CLUSTER BY (liquid clustering): las consultas filtran por fecha y tienda; agrupar físicamente esos datos
# hace que Databricks lea menos archivos. Reemplaza al PARTITION BY + ZORDER clásico.

stream = dedup_stream(parse_pos(spark.readStream.table(f"{CATALOG}.bronze.pos_events_raw")))


def write_batch(df, batch_id):
    ok, bad = split_valid(df)
    ok = ok.drop("_json", "_kafka_key", "_kafka_partition", "_kafka_offset", "_kafka_ts")
    ok.createOrReplaceTempView("batch_ok")
    df.sparkSession.sql(f"""MERGE INTO {TARGET} t USING batch_ok s ON t.event_id = s.event_id
                           WHEN NOT MATCHED THEN INSERT *""")
    bad.write.mode("append").option("mergeSchema", "true").saveAsTable(QUAR)


try:
    q = (stream.writeStream.foreachBatch(write_batch)
         .option("checkpointLocation", f"{CHECKPOINTS}/silver_pos").trigger(availableNow=True).start())
    q.awaitTermination()
    # En serverless, foreachBatch corre del lado del servidor: modificar un dict local NO funciona
    # (siempre daba 0 → P-18). Se cuenta en las tablas lo escrito en esta corrida.
    ok_n = spark.table(TARGET).filter(f"ingest_ts >= '{started:%Y-%m-%d %H:%M:%S}'").count()
    bad_n = spark.table(QUAR).filter(f"ingest_ts >= '{started:%Y-%m-%d %H:%M:%S}'").count() if spark.catalog.tableExists(QUAR) else 0
    log_run("silver_pos", "SUCCESS", ok_n, started=started)
    if bad_n:
        print(f"⚠️ {bad_n} filas a cuarentena — revisar {QUAR}")
except Exception as e:
    log_run("silver_pos", "FAILED", 0, str(e), started)
    raise
