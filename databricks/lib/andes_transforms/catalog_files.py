"""Normalización de archivos de proveedores (listas de precios) y stock del WMS.

INC-01 (schema drift): un proveedor renombró `precio_lista` → `precio_lista_ars` y agregó `moneda`.
La versión ingenua (`select("precio_lista")`) dejaba el precio en NULL para todo ese proveedor y
el margen del dashboard se iba a 100%. La solución definitiva tiene tres partes:
  1. Auto Loader con schemaEvolutionMode=rescue: lo inesperado no rompe la ingesta, cae en
     la columna `_rescued_data` (no se pierde nada).
  2. Un mapa de ALIAS versionado en el repo: cuando un proveedor cambia, se agrega el alias con
     un PR (con test), no se edita a mano en prod.
  3. Una regla de calidad: si queda un precio nulo, la fila va a cuarentena y salta la alerta.
"""
from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

PRICE_ALIASES = {
    "precio_lista": ["precio_lista", "precio_lista_ars", "precio", "pvp"],   # pvp: INC-01 v2 (2026-12-05)
    "costo": ["costo", "costo_ars"],
}


def _first_present(df: DataFrame, candidates: list[str]):
    cols = [F.col(c) for c in candidates if c in df.columns]
    if "_rescued_data" in df.columns:  # Auto Loader guarda columnas desconocidas como JSON acá
        cols += [F.get_json_object("_rescued_data", f"$.{c}") for c in candidates]
    return F.coalesce(*cols).cast("double") if cols else F.lit(None).cast("double")


def normalize_prices(df: DataFrame, supplier_from_path: bool = True) -> DataFrame:
    out = df.select(
        F.col("sku"),
        F.col("descripcion"),
        _first_present(df, PRICE_ALIASES["precio_lista"]).alias("precio_lista"),
        _first_present(df, PRICE_ALIASES["costo"]).alias("costo"),
        F.to_date("vigencia_desde").alias("vigencia_desde"),
        *([F.col("_source_file")] if "_source_file" in df.columns else []),
    )
    if supplier_from_path and "_source_file" in df.columns:
        out = out.withColumn("proveedor_id", F.regexp_extract("_source_file", r"(PRV\d{2})_", 1))
    return out.withColumn("dq_reason", F.when(F.col("precio_lista").isNull(), "precio_nulo")
                          .when(F.col("costo") > F.col("precio_lista"), "costo_mayor_a_precio"))


def stock_alerts(stock: DataFrame) -> DataFrame:
    return stock.withColumn("bajo_minimo", F.col("stock_unidades") < F.col("stock_minimo"))
