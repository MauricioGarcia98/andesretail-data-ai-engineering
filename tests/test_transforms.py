"""Tests de las transformaciones con PySpark local (corren en CI, sin Databricks ni nube).

Cada incidente del laboratorio tiene su test: así se garantiza que el arreglo no se pierda.
"""
import json
from datetime import datetime, timedelta

import pytest
from andes_transforms.catalog_files import normalize_prices
from andes_transforms.incremental import incremental_query, merge_sql
from andes_transforms.pos import dedup_batch, parse_pos, split_valid
from pyspark.sql import SparkSession


@pytest.fixture(scope="session")
def spark():
    s = (SparkSession.builder.master("local[1]").appName("tests")
         .config("spark.sql.shuffle.partitions", "1").config("spark.ui.enabled", "false").getOrCreate())
    yield s
    s.stop()


def _event(**kw):
    base = {"event_id": "e1", "event_type": "sale", "store_id": "T001", "pos_id": "T001-POS01",
            "ticket_id": "t1", "line_no": 1, "sku": "SKU00001", "qty": 2, "unit_price": 1000.0,
            "discount_pct": 0.0, "payment_method": "debito", "customer_id": None,
            "event_ts": "2026-12-04T19:00:00-03:00", "sent_ts": "2026-12-04T19:00:01-03:00", "schema_version": 1}
    base.update(kw)
    return base


def _raw(spark, events):
    return spark.createDataFrame([(json.dumps(e), datetime(2026, 12, 4, 22, i)) for i, e in enumerate(events)],
                                 "value string, ingest_ts timestamp")


def test_parse_calcula_montos(spark):
    row = parse_pos(_raw(spark, [_event(discount_pct=0.2)])).collect()[0]
    assert row.gross_amount == 2000.0 and row.net_amount == 1600.0
    assert str(row.sale_date) == "2026-12-04"


def test_inc02_duplicados_se_eliminan(spark):
    df = parse_pos(_raw(spark, [_event(), _event(), _event(event_id="e2")]))
    assert dedup_batch(df).count() == 2


def test_inc05_cantidades_negativas_van_a_cuarentena(spark):
    df = parse_pos(_raw(spark, [_event(), _event(event_id="e2", qty=-3), _event(event_id="e3", unit_price=0.0),
                                _event(event_id="e4", event_type="return", qty=-1)]))
    ok, bad = split_valid(df)
    assert ok.count() == 2  # venta normal + devolución legítima
    assert {r.dq_reason for r in bad.collect()} == {"venta_con_cantidad_no_positiva", "precio_no_positivo"}


def test_json_corrupto_no_rompe_el_stream(spark):
    raw = spark.createDataFrame([("{no es json", datetime(2026, 12, 4))], "value string, ingest_ts timestamp")
    ok, bad = split_valid(parse_pos(raw))
    assert ok.count() == 0 and bad.count() == 1


def test_inc01_schema_drift_precio_renombrado(spark):
    viejo = spark.createDataFrame([("SKU1", "x", 100.0, 70.0, "2026-12-03", "PRV03_2026-12-03.csv")],
                                  "sku string, descripcion string, precio_lista double, costo double, vigencia_desde string, _source_file string")
    nuevo = spark.createDataFrame([("SKU1", "x", 110.0, 75.0, "2026-12-04", "ARS", "PRV03_2026-12-04.csv")],
                                  "sku string, descripcion string, precio_lista_ars double, costo double, vigencia_desde string, moneda string, _source_file string")
    for df, precio in [(viejo, 100.0), (nuevo, 110.0)]:
        r = normalize_prices(df).collect()[0]
        assert r.precio_lista == precio and r.dq_reason is None and r.proveedor_id == "PRV03"


def test_incremental_aplica_solapamiento():
    q = incremental_query("dbo.orders", datetime(2026, 12, 4, 10, 0), overlap_minutes=10)
    assert "2026-12-04 09:50:00" in q


def test_merge_es_idempotente():
    # MERGE necesita Delta Lake; acá validamos la forma del SQL (la prueba real corre en Databricks dev).
    sql = merge_sql("silver.orders", "src", ["order_id"])
    assert "WHEN MATCHED AND s.updated_at > t.updated_at" in sql  # solo pisa si es más nuevo
    assert "ROW_NUMBER()" in sql                                   # dedup del solapamiento
    assert incremental_query("dbo.orders", None).count("2000-01-01") == 0  # 2000-01-01 menos overlap
    assert (datetime(2000, 1, 1) - timedelta(minutes=10)).strftime("%Y") in incremental_query("dbo.orders", None)


def test_inc01_v2_proveedor_manda_pvp(spark):
    """Simulacro 2026-12-05: PRV03 vuelve a cambiar el layout y ahora manda `pvp`.
    Escrito ANTES del arreglo: falla sin el alias (precio_nulo → cuarentena)."""
    df = spark.createDataFrame([("SKU1", "x", 75.0, "2026-12-06", 120.0, "PRV03_2026-12-06.csv")],
                               "sku string, descripcion string, costo double, vigencia_desde string, pvp double, _source_file string")
    r = normalize_prices(df).collect()[0]
    assert r.precio_lista == 120.0 and r.dq_reason is None
