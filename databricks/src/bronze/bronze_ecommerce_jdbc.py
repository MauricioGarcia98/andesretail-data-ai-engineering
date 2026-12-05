# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze · E-commerce desde Azure SQL (incremental por watermark)
# MAGIC Lee solo lo que cambió desde la última corrida (`updated_at > watermark - 10 min`).
# MAGIC Ver explicación completa en `lib/andes_transforms/incremental.py`.
# MAGIC
# MAGIC **INC-06:** Azure SQL (oferta gratis) se auto-pausa y tiene 100.000 vCore-segundos/mes. La primera conexión
# MAGIC tras una pausa tarda ~1 min en "despertar" la base → timeout. Por eso `loginTimeout=90` y reintentos en Airflow.

# COMMAND ----------
# MAGIC %run ../_common

# COMMAND ----------
from datetime import UTC, datetime

from andes_transforms.incremental import incremental_query
from pyspark.sql import functions as F

started = datetime.now(UTC)
SQL_SERVER = param("sql_server", "sql-andesretail-dev.database.windows.net")
SQL_DB = param("sql_database", "andes_ecommerce")
user = dbutils.secrets.get("andes-kv", "sql-reader-user")        # noqa: F821
password = dbutils.secrets.get("andes-kv", "sql-reader-password")  # noqa: F821
url = (f"jdbc:sqlserver://{SQL_SERVER}:1433;database={SQL_DB};encrypt=true;"
       f"trustServerCertificate=false;loginTimeout=90")

TABLES = {  # tabla origen → columna de watermark
    "dbo.orders": "updated_at",
    "dbo.customers": "updated_at",
    "dbo.reviews": "created_at",
}


def get_wm(src):
    r = spark.sql(f"SELECT max(watermark) wm FROM {CATALOG}.ops.watermarks WHERE source = '{src}'").first()
    return r.wm if r else None


total = 0
try:
    for table, col in TABLES.items():
        wm = get_wm(table)
        df = (spark.read.format("jdbc").option("url", url).option("user", user).option("password", password)
              .option("dbtable", incremental_query(table, wm, column=col)).load())
        df = df.withColumn("ingest_ts", F.current_timestamp()).withColumn("_run_id", F.lit(RUN_ID))
        df.cache()
        n = df.count()
        if n:
            name = table.split(".")[1]
            df.write.mode("append").option("mergeSchema", "true").saveAsTable(f"{CATALOG}.bronze.ecom_{name}_raw")
            new_wm = df.agg(F.max(col)).first()[0]
            # El watermark se guarda DESPUÉS de escribir con éxito (si falla antes, se reintenta desde el viejo)
            spark.sql(f"INSERT INTO {CATALOG}.ops.watermarks VALUES ('{table}', TIMESTAMP '{new_wm}', current_timestamp())")
        total += n
        df.unpersist()

    # order_items no tiene updated_at: se traen los ítems de los pedidos que cambiaron en esta corrida
    changed = spark.table(f"{CATALOG}.bronze.ecom_orders_raw").filter(F.col("_run_id") == RUN_ID).select("order_id")
    if changed.limit(1).count():
        ids = ",".join(f"'{r.order_id}'" for r in changed.distinct().collect())
        items = (spark.read.format("jdbc").option("url", url).option("user", user).option("password", password)
                 .option("dbtable", f"(SELECT * FROM dbo.order_items WHERE order_id IN ({ids})) AS i").load())
        items.withColumn("ingest_ts", F.current_timestamp()).withColumn("_run_id", F.lit(RUN_ID)) \
            .write.mode("append").saveAsTable(f"{CATALOG}.bronze.ecom_order_items_raw")
    log_run("bronze_ecommerce_jdbc", "SUCCESS", total, started=started)
except Exception as e:
    log_run("bronze_ecommerce_jdbc", "FAILED", 0, str(e), started)
    raise
