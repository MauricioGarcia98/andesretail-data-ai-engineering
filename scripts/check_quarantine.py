"""Falla (exit 1) si hay filas en cuarentena. En Airflow eso pone la tarea en rojo y dispara la alerta.

Por qué fallar y no solo avisar: si la cuarentena crece en silencio, Finanzas ve ventas de menos
y nadie sabe por qué. Una tarea roja obliga a mirar.
"""
import glob
import sys

import duckdb

files = glob.glob(sys.argv[1] if len(sys.argv) > 1 else "_local/silver/pos_quarantine/*.parquet")
if not files:  # Spark no escribe archivos de datos si el DataFrame está vacío
    print("filas en cuarentena: 0")
    sys.exit(0)
rows = duckdb.sql(f"select dq_reason, count(*) n from read_parquet({files}) group by 1 order by 2 desc").fetchall()
total = sum(n for _, n in rows)
print(f"filas en cuarentena: {total}")
for reason, n in rows:
    print(f"  - {reason}: {n}")
sys.exit(1 if total else 0)
