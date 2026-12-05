"""Carga incremental desde Azure SQL con watermark.

Idea: en vez de copiar TODA la tabla de pedidos cada vez (caro y lento), se copian solo las filas
con `updated_at` mayor al último valor procesado (el "watermark"), guardado en ops.watermarks.

Tres detalles que separan un Jr de un Jr+:
  1. Se usa `updated_at`, no `created_at`: si no, nunca te enterás de que un pedido pasó a
     "delivered" o "cancelled".
  2. Se resta un SOLAPAMIENTO (overlap) de algunos minutos: transacciones que se confirmaron
     tarde en la base podrían tener un updated_at apenas menor al watermark y perderse.
     El solapamiento trae algunas filas repetidas → por eso silver hace MERGE (idempotente).
  3. El watermark se actualiza DESPUÉS de escribir con éxito. Si el job falla en el medio,
     la próxima corrida retoma desde el valor anterior (no se pierden datos).
"""
from __future__ import annotations

from datetime import datetime, timedelta

DEFAULT_WM = datetime(2000, 1, 1)


def incremental_query(table: str, watermark: datetime | None, overlap_minutes: int = 10,
                      column: str = "updated_at") -> str:
    wm = (watermark or DEFAULT_WM) - timedelta(minutes=overlap_minutes)
    return f"(SELECT * FROM {table} WHERE {column} > '{wm:%Y-%m-%d %H:%M:%S}') AS src"


def merge_sql(target: str, source_view: str, keys: list[str], order_col: str = "updated_at") -> str:
    """MERGE idempotente: si la fila existe y la nueva es más reciente, actualiza; si no, inserta.
    Correrlo dos veces con los mismos datos deja la tabla igual (eso es idempotencia)."""
    on = " AND ".join(f"t.{k} = s.{k}" for k in keys)
    dedup = f"(SELECT * FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY {', '.join(keys)} ORDER BY {order_col} DESC) rn FROM {source_view}) WHERE rn = 1)"
    return (f"MERGE INTO {target} t USING {dedup} s ON {on} "
            f"WHEN MATCHED AND s.{order_col} > t.{order_col} THEN UPDATE SET * "
            f"WHEN NOT MATCHED THEN INSERT *")
