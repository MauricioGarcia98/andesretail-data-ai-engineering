# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze · Ventas POS desde Event Hubs (protocolo Kafka)
# MAGIC **Qué hace:** lee los eventos nuevos del tópico `pos-sales` y los guarda crudos en `bronze.pos_events_raw`.
# MAGIC
# MAGIC **Por qué crudo:** si mañana descubrimos un bug en la limpieza, podemos reprocesar desde bronze sin
# MAGIC pedirle a las tiendas que reenvíen nada (Event Hubs Standard solo guarda 7 días).
# MAGIC
# MAGIC **Por qué `trigger(availableNow=True)` y no streaming 24/7:** el negocio pide alertas cada 15 minutos,
# MAGIC no cada segundo. Un cluster prendido 24/7 cuesta ~100 veces más. Airflow lo dispara cada 15 min, procesa
# MAGIC todo lo pendiente y se apaga. El checkpoint recuerda hasta qué offset leyó, así que no se pierde ni repite nada.

# COMMAND ----------
# MAGIC %run ../_common

# COMMAND ----------
from datetime import UTC, datetime

from pyspark.sql import functions as F

started = datetime.now(UTC)
EH_NAMESPACE = param("eh_namespace", "evh-andesretail-dev")
TOPIC = param("topic", "pos-sales")
# La connection string NUNCA va en el código: vive en Key Vault y se lee por un secret scope.
conn = dbutils.secrets.get(scope="andes-kv", key="eventhubs-listen-connection-string")  # noqa: F821

kafka_options = {
    "kafka.bootstrap.servers": f"{EH_NAMESPACE}.servicebus.windows.net:9093",
    "subscribe": TOPIC,
    "kafka.security.protocol": "SASL_SSL",
    "kafka.sasl.mechanism": "PLAIN",
    # En Databricks la clase de Kafka viene "sombreada" (kafkashaded.*). Usar org.apache.kafka... da
    # "No LoginModule found" — error típico (ver tutorial, sección errores).
    "kafka.sasl.jaas.config": f'kafkashaded.org.apache.kafka.common.security.plain.PlainLoginModule required '
                              f'username="$ConnectionString" password="{conn}";',
    "startingOffsets": "earliest",      # solo aplica la PRIMERA vez; después manda el checkpoint
    "failOnDataLoss": "false",          # si Event Hubs ya borró offsets viejos (retención), seguir y alertar
    "maxOffsetsPerTrigger": "200000",   # límite por micro-batch para no saturar el cluster tras una caída
}

raw = (spark.readStream.format("kafka").options(**kafka_options).load()
       .select(F.col("value").cast("string").alias("value"),
               F.col("key").cast("string").alias("_kafka_key"),
               F.col("partition").alias("_kafka_partition"),
               F.col("offset").alias("_kafka_offset"),
               F.col("timestamp").alias("_kafka_ts"),
               F.current_timestamp().alias("ingest_ts")))

try:
    q = (raw.writeStream.format("delta")
         .option("checkpointLocation", f"{CHECKPOINTS}/bronze_pos_events")
         .trigger(availableNow=True)
         .toTable(f"{CATALOG}.bronze.pos_events_raw"))
    q.awaitTermination()
    rows = sum(p.get("numInputRows", 0) for p in q.recentProgress)
    log_run("bronze_pos_stream", "SUCCESS", rows, started=started)
except Exception as e:  # registrar y re-lanzar: el job tiene que quedar en rojo para que Airflow alerte
    log_run("bronze_pos_stream", "FAILED", 0, str(e), started)
    raise
