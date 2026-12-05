# Imagen de Airflow con lo que necesitan los DAGs: provider de Databricks, dbt y SDK de Azure.
# Por qué una imagen propia y no `pip install` al arrancar: arranque reproducible y rápido; si una
# dependencia rompe, rompe en el build (CI), no a las 5 AM en producción.
FROM apache/airflow:3.1.7-python3.12
RUN pip install --no-cache-dir apache-airflow-providers-databricks dbt-databricks==1.11.* azure-identity azure-storage-file-datalake
