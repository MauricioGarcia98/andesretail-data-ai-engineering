"""Falla si algún DAG tiene errores de import (lo mismo que verías en rojo arriba de la UI)."""
import sys

sys.path.insert(0, "airflow/dags")  # el scheduler agrega la carpeta de DAGs al path; acá lo imitamos

from airflow.models.dagbag import DagBag  # noqa: E402

bag = DagBag(dag_folder="airflow/dags", include_examples=False)
for f, err in bag.import_errors.items():
    print(f"❌ {f}\n{err}")
print(f"DAGs OK: {sorted(bag.dag_ids)}")
sys.exit(1 if bag.import_errors or not bag.dag_ids else 0)
