"""Pipeline LOCAL de punta a punta (sin nube): generador → bronze → silver (Parquet) → dbt (DuckDB).

Para qué sirve:
  - Probar todo el flujo en tu Codespace o en CI gratis, en minutos, antes de gastar en Azure.
  - Reproducir incidentes en "dev local" (paso 6 de cada runbook).
Usa EXACTAMENTE las mismas funciones (andes_transforms) que los notebooks de Databricks.

Uso:  python scripts/local_pipeline.py --days 14 --out _local
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generator"), str(ROOT / "databricks" / "lib")]

from andes_gen import catalog  # noqa: E402
from andes_gen.events import (  # noqa: E402
    ART,
    REVIEW_TXT,
    apply_chaos,
    demand_factor,
    ecommerce_order,
    pos_ticket,
    stock_snapshot,
    supplier_price_rows,
)


def generate(days: int, tickets_per_hour: int, chaos: str | None):
    rnd = random.Random(7)
    stores, products, customers = catalog.build_stores(), catalog.build_products(), catalog.build_customers(5000)
    ids = [c.customer_id for c in customers]
    pos, orders, items, reviews, prices, stock = [], [], [], [], [], []
    start = date.today() - timedelta(days=days)
    for d in range(days):
        day = start + timedelta(days=d)
        for hour in range(8, 23):
            ts0 = datetime(day.year, day.month, day.day, hour, tzinfo=ART)
            for _ in range(int(tickets_per_hour * demand_factor(ts0))):
                ts = ts0 + timedelta(seconds=rnd.randint(0, 3599))
                pos += pos_ticket(rnd, stores, products, ids, ts)
        for _ in range(rnd.randint(60, 120)):
            ts = datetime(day.year, day.month, day.day, rnd.randint(0, 23), rnd.randint(0, 59))
            o = ecommerce_order(rnd, products, ids, ts)
            age = days - d
            o["status"] = "delivered" if age > 3 else rnd.choice(["created", "paid", "shipped"])
            if rnd.random() < 0.04:
                o["status"] = "cancelled"
            o["updated_at"] = ts + timedelta(days=min(age, 3))
            for i, it in enumerate(o.pop("items"), 1):
                items.append({"order_id": o["order_id"], "line_no": i, **it})
            orders.append(o)
            if o["status"] == "delivered" and rnd.random() < 0.3:
                r = rnd.choices([5, 4, 3, 2, 1], weights=[40, 30, 15, 8, 7])[0]
                reviews.append({"review_id": len(reviews) + 1, "order_id": o["order_id"], "rating": r,
                                "comentario": rnd.choice(REVIEW_TXT[r]), "created_at": o["updated_at"]})
        for prv in catalog.PROVEEDORES:
            for row in supplier_price_rows(rnd, products, prv, str(day)):
                prices.append({**row, "_source_file": f"{prv}_{day}.csv"})
        stock += stock_snapshot(rnd, stores, products, str(day))
    pos = apply_chaos(pos, chaos, rnd)
    return stores, products, customers, pos, orders, items, reviews, prices, stock


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--tickets-per-hour", type=int, default=25)
    ap.add_argument("--out", default="_local")
    ap.add_argument("--chaos", choices=["duplicates", "late", "negative"])
    a = ap.parse_args()

    from andes_transforms.catalog_files import normalize_prices
    from andes_transforms.pos import dedup_batch, parse_pos, split_valid
    from pyspark.sql import SparkSession
    from pyspark.sql import functions as F

    out = Path(a.out).resolve()
    spark = (SparkSession.builder.master("local[2]").appName("andes-local")
             .config("spark.sql.shuffle.partitions", "4").config("spark.ui.enabled", "false")
             .config("spark.sql.session.timeZone", "America/Argentina/Buenos_Aires").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    stores, products, customers, pos, orders, items, reviews, prices, stock = generate(a.days, a.tickets_per_hour, a.chaos)

    # bronze: el JSON tal cual llegaría por Kafka
    raw = spark.createDataFrame([(json.dumps(e), datetime.now()) for e in pos], "value string, ingest_ts timestamp")
    silver_pos, quarantine = split_valid(dedup_batch(parse_pos(raw)))
    silver_pos = silver_pos.drop("_json")

    def save(df, name):
        df.coalesce(1).write.mode("overwrite").parquet(str(out / "silver" / name))
        print(f"  silver.{name:<22} {df.count():>8} filas")

    print(f"Generados {len(pos)} eventos POS (chaos={a.chaos})")
    save(silver_pos, "pos_sales_lines")
    save(quarantine.drop("_json"), "pos_quarantine")
    save(spark.createDataFrame(orders), "orders")
    save(spark.createDataFrame(items), "order_items")
    save(spark.createDataFrame([c.__dict__ for c in customers]), "customers")
    save(spark.createDataFrame(reviews), "reviews")
    p = normalize_prices(spark.createDataFrame(prices))
    save(p.filter("dq_reason IS NULL").drop("dq_reason"), "supplier_prices")
    save(spark.createDataFrame(stock).withColumn("fecha", F.to_date("fecha")), "stock_daily")
    save(spark.createDataFrame([s.__dict__ for s in stores]), "stores")
    save(spark.createDataFrame([x.__dict__ for x in products]), "products")
    spark.stop()


if __name__ == "__main__":
    main()
