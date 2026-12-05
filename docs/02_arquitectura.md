# 02 · Arquitectura

## Vista general (lo que le mostrás a un reclutador)
```mermaid
flowchart LR
  subgraph Fuentes["Fuentes (simuladas en Codespaces)"]
    POS[POS tiendas]:::src
    ECOM[E-commerce]:::src
    PRV[Proveedores CSV]:::src
    WMS[WMS stock JSON]:::src
  end
  subgraph Azure
    EH[(Event Hubs<br/>Kafka)]
    SQL[(Azure SQL)]
    ADLS[(ADLS Gen2<br/>landing)]
    KV[Key Vault]
    subgraph DBX[Azure Databricks + Unity Catalog]
      B[Bronze] --> S[Silver] --> G[Gold · dbt]
      AI[Agente IA ops]
    end
    AF[Airflow en VM]
  end
  POS --> EH --> B
  ECOM --> SQL --> B
  PRV --> ADLS
  WMS --> ADLS --> B
  AF -. dispara .-> DBX
  KV -. secretos .-> DBX
  G --> DASH[Dashboards / Analytics]
  G --> AI
  classDef src fill:#eef,stroke:#88a
```

## Vista detallada (flujo de datos)
```mermaid
flowchart TB
  gen["andes_gen (Python)"] -->|"Kafka SASL_SSL :9093"| eh["Event Hubs · pos-sales · 4 particiones · 72 h"]
  gen -->|"INSERT/UPDATE"| sql["Azure SQL · orders, order_items, customers, reviews"]
  gen -->|"CSV/JSONL"| landing["ADLS landing/proveedores · landing/wms"]

  eh -->|"readStream kafka · availableNow · checkpoint"| b1["bronze.pos_events_raw"]
  landing -->|"Auto Loader · rescue"| b2["bronze.supplier_prices_raw / wms_stock_raw"]
  sql -->|"JDBC incremental · watermark updated_at"| b3["bronze.ecom_*_raw"]

  b1 -->|"parse · dedup 2h · calidad"| s1["silver.pos_sales_lines"]
  b1 --> q1["silver.pos_quarantine"]
  b3 -->|"MERGE por llave"| s2["silver.orders / order_items / customers / reviews"]
  b2 -->|"alias de columnas · cuarentena"| s3["silver.supplier_prices / stock_daily"]

  s1 & s2 & s3 -->|"dbt build"| g["gold.fct_sales · dim_* · agg_daily_sales · stock_alerts · review_sentiment"]
  runs["ops.pipeline_runs / incidents"] --> agent["Agente IA (Model Serving)"]

  af1["Airflow andes_pos_15min (*/15 8-23)"] -.-> b1
  af2["Airflow andes_daily (05:00)"] -.-> b2 & b3
  af2 -.-> g
```

## Contrato de cada capa
| Capa | Garantiza | NO garantiza | Quién la usa |
|---|---|---|---|
| **Bronze** | todo lo que llegó, tal cual, con metadatos de llegada | limpieza, unicidad | solo ingeniería (reprocesos, auditoría) |
| **Silver** | tipos correctos, sin duplicados, reglas de calidad aplicadas, cuarentena aparte | lógica de negocio | ingeniería, data science |
| **Gold** | definiciones de negocio únicas (venta neta, margen), testeadas y documentadas | — | analistas, dashboards, IA |

## Entornos
| | dev | prod |
|---|---|---|
| Catálogo | `andes_dev` | `andes_prod` |
| Quién escribe | cada desarrollador | solo el service principal de CI/CD |
| Despliegue | `databricks bundle deploy -t dev` | GitHub Actions al mergear a `main` (con aprobación) |
| dbt | `--target dev` | `--target prod` |
| Local/CI | DuckDB + PySpark (gratis) | — |
