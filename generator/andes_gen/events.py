"""Generación de eventos de negocio: ventas POS, pedidos e-commerce, archivos de proveedor y stock.

Reglas de realismo (y por qué):
- Curva horaria: un super vende poco a las 8 y mucho a las 19. Si todo fuera uniforme, ningún
  análisis de "hora pico" tendría sentido.
- Fin de semana +35%: patrón clásico del retail.
- 40% de tickets sin cliente identificado: en la vida real no todos usan la tarjeta del club.
- Devoluciones (~2%): sin ellas, la "venta neta" sería igual a la bruta y no habría incidente de
  "el dashboard no cuadra con finanzas".
- `event_id` único por línea: es la llave para deduplicar. Kafka garantiza "al menos una vez",
  no "exactamente una vez": los duplicados VAN a llegar.
- `event_ts` (cuándo pasó) distinto de `sent_ts` (cuándo se envió): permite simular datos tardíos.

Modo caos (para los incidentes del laboratorio): ver `apply_chaos`.
"""
from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta, timezone

from .catalog import Product, Store

HOURLY_CURVE = {8: 0.3, 9: 0.5, 10: 0.7, 11: 0.9, 12: 1.1, 13: 1.0, 14: 0.7, 15: 0.6, 16: 0.7,
                17: 0.9, 18: 1.3, 19: 1.5, 20: 1.3, 21: 0.8, 22: 0.4}
PAYMENT = ["debito", "credito", "efectivo", "qr_billetera"]
ART = timezone(timedelta(hours=-3))


def demand_factor(ts: datetime) -> float:
    base = HOURLY_CURVE.get(ts.hour, 0.05)
    if ts.weekday() >= 5:
        base *= 1.35
    return base


def pos_ticket(rnd: random.Random, stores: list[Store], products: list[Product], customer_ids: list[str],
               ts: datetime) -> list[dict]:
    """Un ticket de caja = varias líneas (un evento por línea, como manda el POS)."""
    store = rnd.choices(stores, weights=[s.peso_ventas for s in stores])[0]
    ticket_id = f"{store.store_id}-{ts:%Y%m%d%H%M%S}-{rnd.randint(1000, 9999)}"
    customer = rnd.choice(customer_ids) if rnd.random() > 0.40 else None
    pay = rnd.choices(PAYMENT, weights=[4, 3, 2, 2])[0]
    is_return = rnd.random() < 0.02
    lines = []
    for line_no, p in enumerate(rnd.sample(products, k=rnd.randint(1, 8)), start=1):
        qty = rnd.choices([1, 2, 3, 4, 6], weights=[60, 20, 10, 6, 4])[0]
        promo = rnd.random() < 0.15
        lines.append({
            "event_id": str(uuid.uuid4()),
            "event_type": "return" if is_return else "sale",
            "store_id": store.store_id,
            "pos_id": f"{store.store_id}-POS{rnd.randint(1, 12):02d}",
            "ticket_id": ticket_id,
            "line_no": line_no,
            "sku": p.sku,
            "qty": -qty if is_return else qty,
            "unit_price": p.precio_lista,
            "discount_pct": 0.2 if promo else 0.0,
            "payment_method": pay,
            "customer_id": customer,
            "event_ts": ts.isoformat(),
            "sent_ts": datetime.now(ART).isoformat(),
            "schema_version": 1,
        })
    return lines


def apply_chaos(events: list[dict], mode: str | None, rnd: random.Random) -> list[dict]:
    """Rompe los datos a propósito, igual que se rompen en producción.

    - duplicates: el POS reintenta el envío porque no recibió el ACK → mismo event_id dos veces (INC-02)
    - late: la tienda estuvo sin internet; los eventos llegan con event_ts de hace 6 horas (INC-03)
    - negative: bug de firmware en el POS → cantidades negativas en ventas y precio 0 (INC-05)
    """
    if not mode:
        return events
    out = list(events)
    if mode == "duplicates":
        out += [dict(e) for e in events if rnd.random() < 0.3]
    elif mode == "late":
        for e in out:
            e["event_ts"] = (datetime.fromisoformat(e["event_ts"]) - timedelta(hours=6)).isoformat()
    elif mode == "negative":
        for e in out:
            if e["event_type"] == "sale" and rnd.random() < 0.5:
                e["qty"] = -abs(e["qty"])
                e["unit_price"] = 0.0
    return out


ORDER_FLOW = ["created", "paid", "shipped", "delivered"]
REVIEW_TXT = {
    5: ["Excelente, llegó antes de lo esperado", "Todo perfecto, recomiendo", "Muy buena atención"],
    4: ["Bien, aunque el envío tardó un poco", "Buen producto, precio razonable"],
    3: ["Normal, nada especial", "Llegó bien pero faltaba un producto"],
    2: ["El envío se demoró una semana", "Producto con la fecha casi vencida"],
    1: ["Nunca llegó el pedido y nadie responde", "Me cobraron dos veces, pésimo"],
}


def ecommerce_order(rnd: random.Random, products: list[Product], customer_ids: list[str], ts: datetime) -> dict:
    items = []
    for p in rnd.sample(products, k=rnd.randint(1, 10)):
        items.append({"sku": p.sku, "qty": rnd.randint(1, 4), "unit_price": p.precio_lista})
    return {
        "order_id": str(uuid.uuid4()),
        "customer_id": rnd.choice(customer_ids),
        "status": "created",
        "created_at": ts,
        "updated_at": ts,
        "total": round(sum(i["qty"] * i["unit_price"] for i in items), 2),
        "items": items,
    }


def supplier_price_rows(rnd: random.Random, products: list[Product], supplier_id: str, day: str,
                        drift: bool | str = False) -> list[dict]:
    """Lista de precios diaria que manda cada proveedor (archivo CSV).

    drift=True (o "v1") simula INC-01: el proveedor cambia el nombre de una columna y agrega otra,
    sin avisar (pasa TODO el tiempo con proveedores externos).
    drift="v2": el proveedor vuelve a cambiar y ahora manda `pvp` (precio de venta al público).
    Este es el que se usó en el simulacro del 2026-12-05: el código todavía no lo conocía.
    """
    rows = []
    inflacion = 1 + rnd.uniform(0.0, 0.04)  # Argentina: los precios se actualizan seguido
    for p in products:
        if p.proveedor_id != supplier_id:
            continue
        precio = round(p.precio_lista * inflacion, 2)
        row = {"sku": p.sku, "descripcion": p.descripcion, "costo": round(p.costo * inflacion, 2),
               "vigencia_desde": day}
        if drift == "v2":
            row["pvp"] = precio                   # tercer nombre para la misma columna
        elif drift:
            row["precio_lista_ars"] = precio      # antes se llamaba precio_lista
            row["moneda"] = "ARS"                 # columna nueva
        else:
            row["precio_lista"] = precio
        rows.append(row)
    return rows


def stock_snapshot(rnd: random.Random, stores: list[Store], products: list[Product], day: str) -> list[dict]:
    """Foto diaria de stock por tienda (la manda el WMS a la noche)."""
    out = []
    for s in stores:
        for p in rnd.sample(products, k=min(60, len(products))):
            stock = max(0, int(rnd.gauss(40 * s.peso_ventas, 25)))
            out.append({"fecha": day, "store_id": s.store_id, "sku": p.sku, "stock_unidades": stock,
                        "stock_minimo": 10})
    return out
