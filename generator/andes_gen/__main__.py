"""CLI del simulador de AndesRetail.

Ejemplos:
    python -m andes_gen seed                         # crea tablas y carga clientes
    python -m andes_gen pos --minutes 10 --tps 3     # ventas POS en vivo hacia Kafka/Event Hubs
    python -m andes_gen pos --minutes 2 --chaos duplicates
    python -m andes_gen ecommerce --orders 300       # pedidos nuevos + avanza estados en Azure SQL
    python -m andes_gen files --date 2026-12-04      # listas de precios + stock en landing
    python -m andes_gen files --drift                # INC-01: el proveedor cambia columnas
    python -m andes_gen files --drift v2             # INC-01 v2: ahora la columna se llama pvp
    python -m andes_gen run --hours 8                # todo junto, en loop (lo que corre en Codespaces)
"""
from __future__ import annotations

import argparse
import logging
import random
import time
from datetime import date, datetime

from . import catalog
from .events import ART, REVIEW_TXT, apply_chaos, demand_factor, ecommerce_order, pos_ticket, stock_snapshot, supplier_price_rows

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("andes_gen")


def masters():
    return catalog.build_stores(), catalog.build_products(), catalog.build_customers()


def cmd_seed(_a):
    from .sinks import FileSink, SqlSink

    stores, products, customers = masters()
    sql = SqlSink()
    sql.init_schema()
    sql.load_customers(catalog.as_dicts(customers))
    fs = FileSink()
    fs.write_csv("maestros/tiendas/tiendas.csv", catalog.as_dicts(stores))
    fs.write_csv("maestros/productos/productos.csv", catalog.as_dicts(products))
    log.info("seed OK: %d tiendas, %d productos, %d clientes", len(stores), len(products), len(customers))


def cmd_pos(a):
    from .sinks import KafkaSink

    stores, products, customers = masters()
    ids = [c.customer_id for c in customers]
    rnd, sink = random.Random(), KafkaSink()
    end, sent = time.time() + a.minutes * 60, 0
    while time.time() < end:
        now = datetime.now(ART)
        n = max(1, int(a.tps * demand_factor(now) + rnd.random()))
        batch = []
        for _ in range(n):
            batch += pos_ticket(rnd, stores, products, ids, now)
        batch = apply_chaos(batch, a.chaos, rnd)
        sink.send(batch)
        sent += len(batch)
        time.sleep(1)
    log.info("POS: %d eventos enviados (errores de entrega: %d)", sent, sink.errors)


def cmd_ecommerce(a):
    from .sinks import SqlSink

    _, products, customers = masters()
    ids, rnd, sql = [c.customer_id for c in customers], random.Random(), SqlSink()
    now = datetime.now(ART).replace(tzinfo=None)
    sql.insert_orders([ecommerce_order(rnd, products, ids, now) for _ in range(a.orders)])
    sql.advance_orders(rnd, now, REVIEW_TXT)
    log.info("e-commerce: %d pedidos nuevos y estados avanzados", a.orders)


def cmd_files(a):
    from .sinks import FileSink

    stores, products, _ = masters()
    day = a.date or str(date.today())
    rnd, fs = random.Random(day), FileSink()
    for prv in catalog.PROVEEDORES:
        drift = a.drift if prv == "PRV03" else False   # ojo: `a.drift and ...` convertía "v2" en True
        fs.write_csv(f"proveedores/precios/{day}/{prv}_{day}.csv", supplier_price_rows(rnd, products, prv, day, drift))
    fs.write_jsonl(f"wms/stock/{day}/stock_{day}.jsonl", stock_snapshot(rnd, stores, products, day))


def cmd_run(a):
    """Loop continuo: POS cada segundo, e-commerce cada 5 min, archivos una vez por día."""
    last_ecom, last_files = 0.0, None
    end = time.time() + a.hours * 3600
    while time.time() < end:
        a.minutes, a.chaos = 1, None
        cmd_pos(a)
        if time.time() - last_ecom > 300:
            a.orders = 80
            cmd_ecommerce(a)
            last_ecom = time.time()
        if last_files != date.today():
            a.date, a.drift = None, False
            cmd_files(a)
            last_files = date.today()


def main():
    p = argparse.ArgumentParser(prog="andes_gen")
    sp = p.add_subparsers(required=True)
    sp.add_parser("seed").set_defaults(fn=cmd_seed)
    s = sp.add_parser("pos")
    s.add_argument("--minutes", type=float, default=5)
    s.add_argument("--tps", type=float, default=3, help="tickets por segundo en hora normal")
    s.add_argument("--chaos", choices=["duplicates", "late", "negative"])
    s.set_defaults(fn=cmd_pos)
    s = sp.add_parser("ecommerce")
    s.add_argument("--orders", type=int, default=200)
    s.set_defaults(fn=cmd_ecommerce)
    s = sp.add_parser("files")
    s.add_argument("--date")
    s.add_argument("--drift", nargs="?", const="v1", default=False, choices=["v1", "v2"],
                   help="INC-01: v1 = precio_lista_ars + moneda · v2 = pvp")
    s.set_defaults(fn=cmd_files)
    s = sp.add_parser("run")
    s.add_argument("--hours", type=float, default=8)
    s.add_argument("--tps", type=float, default=2)
    s.set_defaults(fn=cmd_run)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
