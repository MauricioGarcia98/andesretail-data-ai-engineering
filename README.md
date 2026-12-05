# AndesRetail · Laboratorio E2E de Data & AI Engineering (Azure + Databricks + Kafka + Airflow + dbt)

> Simulación de un equipo de datos real en una cadena de **40 supermercados + e-commerce**: ingesta en tiempo real y batch, lakehouse medallion, orquestación, calidad, CI/CD, un **agente de IA de operaciones** y **6 incidentes de producción reproducibles** con sus runbooks.

## Problemas de negocio que resuelve
Quiebres de stock invisibles · ventas que no cuadran con Finanzas · reportes tarde · márgenes rotos por cambios de proveedores · fallas que se descubren por el usuario · reseñas leídas a mano. → [docs/01_empresa.md](docs/01_empresa.md)

## Arquitectura
```mermaid
flowchart LR
  POS[POS 40 tiendas] -->|Kafka| EH[(Azure Event Hubs)]
  ECOM[E-commerce] --> SQL[(Azure SQL)]
  PRV[Proveedores CSV] & WMS[WMS JSON] --> ADLS[(ADLS Gen2)]
  EH & SQL & ADLS --> B[Bronze] --> S[Silver] --> G[Gold · dbt]
  subgraph Databricks + Unity Catalog
    B; S; G; AG[Agente IA]
  end
  AF[Airflow] -.orquesta.-> B & G
  G --> D[Dashboards / Analytics]
```
Detalle y contratos por capa: [docs/02_arquitectura.md](docs/02_arquitectura.md) · Por qué cada herramienta: [ADRs](docs/decisiones/ADRs.md)

## Stack
| Capa | Herramienta | Por qué (resumen) |
|---|---|---|
| Streaming | Azure Event Hubs (API Kafka) | Kafka administrado y barato |
| Base operacional | Azure SQL (free offer) | fuente transaccional real, carga incremental |
| Lago | ADLS Gen2 | almacenamiento barato con carpetas y permisos |
| Procesamiento | Azure Databricks · Delta · Unity Catalog · Structured Streaming · Auto Loader | batch+streaming+IA+gobierno |
| Transformación | dbt (Databricks + DuckDB para CI) | SQL testeado y documentado |
| Orquestación | Apache Airflow 3 (VM Azure, Docker) | orquestador transversal |
| IA | Model Serving (tool-calling) · AI Functions | agente de operaciones + clasificación de reseñas |
| CI/CD | GitHub Actions · Databricks Asset Bundles | nada llega a prod sin tests y aprobación |
| Seguridad | Key Vault · identidades administradas | cero secretos en el código |

## Incidentes (lo que pasa de verdad en producción)
| # | Incidente | Runbook |
|---|---|---|
| INC-01 | Proveedor cambia columnas (schema drift) | [ver](docs/runbooks/INC-01_schema_drift_proveedor.md) |
| INC-02 | Ventas duplicadas por reintentos | [ver](docs/runbooks/INC-02_eventos_duplicados.md) |
| INC-03 | Ventas tardías (tienda offline) | [ver](docs/runbooks/INC-03_datos_tardios.md) |
| INC-04 | Credencial de Event Hubs rotada | [ver](docs/runbooks/INC-04_credencial_event_hubs_rotada.md) |
| INC-05 | Cantidades negativas (bug POS) | [ver](docs/runbooks/INC-05_cantidades_negativas.md) |
| INC-06 | Azure SQL pausada / sin cuota | [ver](docs/runbooks/INC-06_azure_sql_pausada_o_sin_cuota.md) |

![INC-05 reproducido en dev: la tarea de calidad frena el pipeline](docs/img/af_04_run_inc05_failed.png)

## Correrlo
- **Local (gratis, 10 min):** `pip install -r requirements-dev.txt && pytest -q && python scripts/local_pipeline.py && cd dbt/andes_dbt && DBT_PROFILES_DIR=. dbt build --target local`
- **Azure completo:** [tutorial paso a paso](docs/tutorial/00_indice_y_conceptos.md) (11 capítulos, para principiantes) · costo ≈ 3–6 USD · se borra todo con `infra/azure/teardown.sh`.

## Estructura
```
generator/            simulador de fuentes (POS, e-commerce, proveedores, WMS) con modo caos
databricks/           bundle: jobs bronze/silver + lib/andes_transforms (testeada con PySpark local)
dbt/andes_dbt/        gold: hechos, dimensiones, snapshot SCD2, tests, IA en SQL
airflow/dags/         andes_pos_15min, andes_daily, andes_local_demo
ai/ops_agent/         agente de operaciones (tool calling) + casos de evaluación
infra/                deploy/teardown de Azure, Airflow en VM (docker compose)
scripts/              pipeline local E2E, chequeos, caos
docs/                 empresa, arquitectura, ADRs, runbooks, tutorial, preguntas de entrevista
```

Autor: **Mauricio Nahuel García** · [LinkedIn](https://www.linkedin.com/in/nahuel-garcía-data)
