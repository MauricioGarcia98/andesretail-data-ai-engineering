# Databricks notebook source
# MAGIC %md
# MAGIC # Silver · E-commerce (MERGE) + catálogo de precios + stock
# MAGIC - Pedidos/clientes/reseñas: MERGE por llave, gana el `updated_at` más nuevo (idempotente).
# MAGIC - Precios de proveedores: normalización con alias (INC-01) + cuarentena de precios nulos.
# MAGIC - Stock: foto diaria, se reemplaza la partición del día (`replaceWhere`) → reprocesar no duplica.

# COMMAND ----------
# MAGIC %run ../_common

# COMMAND ----------
from datetime import UTC, datetime

from andes_transforms.catalog_files import normalize_prices
from andes_transforms.incremental import merge_sql
from pyspark.sql import functions as F

started = datetime.now(UTC)
B, S = f"{CATALOG}.bronze", f"{CATALOG}.silver"


# P-28: la app de e-commerce guarda pedidos y reseñas en HORA LOCAL de Argentina (DATETIME2 sin zona),
# pero la tabla de clientes usa SYSUTCDATETIME() (UTC). No controlamos esa app, así que el contrato queda
# documentado acá y silver normaliza todo a UTC. Bronze queda tal cual vino (y el watermark también).
SOURCE_TZ = "America/Argentina/Buenos_Aires"


def merge_table(src_table, target, keys, order_col, local_ts_cols=()):
    if not spark.catalog.tableExists(src_table):
        return 0
    src = spark.table(src_table).drop("ingest_ts", "_run_id", "_rescued_data")
    for c in local_ts_cols:
        src = src.withColumn(c, F.to_utc_timestamp(F.col(c), SOURCE_TZ))
    if not spark.catalog.tableExists(target):
        src.limit(0).write.saveAsTable(target)
    src.createOrReplaceTempView("src")
    spark.sql(merge_sql(target, "src", keys, order_col))
    return spark.table(target).count()


try:
    n = merge_table(f"{B}.ecom_orders_raw", f"{S}.orders", ["order_id"], "updated_at",
                    local_ts_cols=("created_at", "updated_at"))
    n += merge_table(f"{B}.ecom_customers_raw", f"{S}.customers", ["customer_id"], "updated_at")
    n += merge_table(f"{B}.ecom_reviews_raw", f"{S}.reviews", ["review_id"], "created_at",
                     local_ts_cols=("created_at",))
    n += merge_table(f"{B}.ecom_order_items_raw", f"{S}.order_items", ["order_id", "line_no"], "line_no")

    if spark.catalog.tableExists(f"{B}.supplier_prices_raw"):
        prices = normalize_prices(spark.table(f"{B}.supplier_prices_raw"))
        prices.filter("dq_reason IS NULL").drop("dq_reason").write.mode("overwrite").saveAsTable(f"{S}.supplier_prices")
        bad = prices.filter("dq_reason IS NOT NULL")
        bad.write.mode("overwrite").saveAsTable(f"{S}.supplier_prices_quarantine")
        if bad.count():
            raise ValueError(f"INC-01? {bad.count()} precios en cuarentena: revisar {S}.supplier_prices_quarantine")

    if spark.catalog.tableExists(f"{B}.wms_stock_raw"):
        stock = (spark.table(f"{B}.wms_stock_raw").select(F.to_date("fecha").alias("fecha"), "store_id", "sku",
                 F.col("stock_unidades").cast("int"), F.col("stock_minimo").cast("int")))
        stock.write.mode("overwrite").saveAsTable(f"{S}.stock_daily")
    # Maestros: foto completa más reciente (overwrite). Son chicos y cambian poco.
    for raw, target in [("stores_raw", "stores"), ("products_raw", "products")]:
        if spark.catalog.tableExists(f"{B}.{raw}"):
            df = spark.table(f"{B}.{raw}")
            last = df.agg(F.max("ingest_ts")).first()[0]
            (df.filter(F.col("ingest_ts") == last).drop("ingest_ts", "_source_file", "_rescued_data")
               .write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{S}.{target}"))

    # Reseñas: si todavía no hubo entregas, no existe la tabla bronze → se crea silver vacía con su
    # esquema para que dbt (y los dashboards) no fallen por "tabla inexistente" (P-19).
    spark.sql(f"""CREATE TABLE IF NOT EXISTS {S}.reviews (review_id INT, order_id STRING, rating INT,
                  comentario STRING, created_at TIMESTAMP)""")
    log_run("silver_batch", "SUCCESS", n, started=started)
except Exception as e:
    log_run("silver_batch", "FAILED", 0, str(e), started)
    raise
