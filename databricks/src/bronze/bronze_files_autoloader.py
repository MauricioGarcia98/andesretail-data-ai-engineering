# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze · Archivos de proveedores y stock (Auto Loader)
# MAGIC **Auto Loader** (`cloudFiles`) detecta archivos nuevos en ADLS sin listar todo el contenedor cada vez
# MAGIC y recuerda cuáles ya procesó (checkpoint). Alternativa descartada: `spark.read.csv(carpeta)` → relee todo,
# MAGIC duplica datos y no escala.
# MAGIC
# MAGIC **schemaEvolutionMode = rescue:** si un proveedor cambia columnas (INC-01), la ingesta NO se cae; lo
# MAGIC desconocido queda en `_rescued_data` y silver decide qué hacer. Perder un archivo es peor que recibirlo raro.

# COMMAND ----------
# MAGIC %run ../_common

# COMMAND ----------
from datetime import UTC, datetime

from pyspark.sql import functions as F

started = datetime.now(UTC)


def ingest(name: str, fmt: str, path: str, table: str, extra: dict | None = None) -> int:
    opts = {
        "cloudFiles.format": fmt,
        "cloudFiles.schemaLocation": f"{CHECKPOINTS}/schemas/{name}",
        "cloudFiles.schemaEvolutionMode": "rescue",
        "cloudFiles.inferColumnTypes": "true",
        **(extra or {}),
    }
    df = (spark.readStream.format("cloudFiles").options(**opts).load(f"{LANDING}/{path}")
          .withColumn("_source_file", F.col("_metadata.file_path"))
          .withColumn("ingest_ts", F.current_timestamp()))
    q = (df.writeStream.option("checkpointLocation", f"{CHECKPOINTS}/{name}")
         .option("mergeSchema", "true").trigger(availableNow=True).toTable(f"{CATALOG}.bronze.{table}"))
    q.awaitTermination()
    return rows_from(q)


try:
    n = ingest("supplier_prices", "csv", "proveedores/precios/", "supplier_prices_raw", {"header": "true"})
    n += ingest("wms_stock", "json", "wms/stock/", "wms_stock_raw")
    # Datos maestros (tiendas y productos): también llegan como archivo desde el ERP (P-19)
    n += ingest("maestro_tiendas", "csv", "maestros/tiendas/", "stores_raw", {"header": "true"})
    n += ingest("maestro_productos", "csv", "maestros/productos/", "products_raw", {"header": "true"})
    log_run("bronze_files_autoloader", "SUCCESS", n, started=started)
except Exception as e:
    log_run("bronze_files_autoloader", "FAILED", 0, str(e), started)
    raise
