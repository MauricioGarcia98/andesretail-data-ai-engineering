"""Transformaciones de ventas POS (bronze → silver).

Son funciones PURAS sobre DataFrames: no leen ni escriben. ¿Por qué separarlas de los notebooks?
    1. Se pueden testear en tu Codespace o en GitHub Actions con PySpark local, sin Databricks.
    2. El mismo código corre en batch (tests) y en streaming (producción).
    3. Cuando algo se rompe en prod, reproducís el bug con un test antes de tocar nada.
"""
from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, IntegerType, StringType, StructField, StructType

POS_SCHEMA = StructType([
    StructField("event_id", StringType()),
    StructField("event_type", StringType()),
    StructField("store_id", StringType()),
    StructField("pos_id", StringType()),
    StructField("ticket_id", StringType()),
    StructField("line_no", IntegerType()),
    StructField("sku", StringType()),
    StructField("qty", IntegerType()),
    StructField("unit_price", DoubleType()),
    StructField("discount_pct", DoubleType()),
    StructField("payment_method", StringType()),
    StructField("customer_id", StringType()),
    StructField("event_ts", StringType()),
    StructField("sent_ts", StringType()),
    StructField("schema_version", IntegerType()),
])
# Por qué un schema explícito y no inferido: en streaming no se puede inferir (no hay "todo el
# archivo" para mirar), y si un POS manda un campo raro no queremos que cambie el tipo de una
# columna en silencio. Lo que no matchea queda en `_corrupt` y va a cuarentena.


def parse_pos(raw: DataFrame, value_col: str = "value") -> DataFrame:
    """Convierte el JSON crudo de Kafka en columnas tipadas."""
    parsed = raw.withColumn("_json", F.col(value_col).cast("string")).withColumn(
        "p", F.from_json("_json", POS_SCHEMA, {"mode": "PERMISSIVE"}))
    return (parsed.select("p.*", "_json", *[c for c in raw.columns if c.startswith("_kafka") or c == "ingest_ts"])
            .withColumn("event_ts", F.to_timestamp("event_ts"))
            .withColumn("sent_ts", F.to_timestamp("sent_ts"))
            .withColumn("sale_date", F.to_date("event_ts"))
            .withColumn("gross_amount", F.col("qty") * F.col("unit_price"))
            .withColumn("net_amount", F.round(F.col("qty") * F.col("unit_price") * (1 - F.col("discount_pct")), 2)))


def quality_flags(df: DataFrame) -> DataFrame:
    """Marca cada fila con el motivo por el que NO es válida (o null si está OK).

    Reglas de negocio (vienen de hablar con Finanzas y Operaciones, no de la técnica):
      - una venta tiene cantidad > 0; una devolución, cantidad < 0
      - precio unitario > 0
      - event_id, store_id y sku obligatorios
    """
    reason = (F.when(F.col("event_id").isNull() | F.col("store_id").isNull() | F.col("sku").isNull(), "campos_obligatorios_nulos")
              .when(F.col("event_ts").isNull(), "fecha_invalida")
              .when((F.col("event_type") == "sale") & (F.col("qty") <= 0), "venta_con_cantidad_no_positiva")
              .when((F.col("event_type") == "return") & (F.col("qty") >= 0), "devolucion_con_cantidad_no_negativa")
              .when(F.col("unit_price") <= 0, "precio_no_positivo"))
    return df.withColumn("dq_reason", reason)


def split_valid(df: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Separa válidos y cuarentena. Nunca se BORRA un dato malo: se aparta y se investiga.
    Borrarlo esconde el problema; dejarlo pasar contamina los reportes de Finanzas."""
    flagged = quality_flags(df)
    return flagged.filter("dq_reason IS NULL").drop("dq_reason"), flagged.filter("dq_reason IS NOT NULL")


def dedup_batch(df: DataFrame) -> DataFrame:
    """Deduplicación en batch (tests, backfills): una fila por event_id, la primera que llegó."""
    from pyspark.sql.window import Window

    order_col = "ingest_ts" if "ingest_ts" in df.columns else "sent_ts"
    w = Window.partitionBy("event_id").orderBy(F.col(order_col).asc())
    return df.withColumn("_rn", F.row_number().over(w)).filter("_rn = 1").drop("_rn")


def dedup_stream(df: DataFrame, watermark: str = "2 hours") -> DataFrame:
    """Deduplicación en streaming.

    `dropDuplicatesWithinWatermark` recuerda los event_id vistos durante `watermark` y descarta
    repetidos. ¿Por qué no `dropDuplicates` a secas? Porque guardaría TODOS los ids para siempre
    en el estado del stream y la memoria crecería sin límite hasta que el job muera (OOM).
    ¿Por qué 2 horas? Los reintentos del POS ocurren en segundos/minutos; 2 h da margen sin
    inflar el estado. Duplicados que lleguen después de 2 h los atrapa el test `unique` de dbt.
    """
    return df.withWatermark("event_ts", watermark).dropDuplicatesWithinWatermark(["event_id"])
