# Decisiones de arquitectura (ADRs)

> Un ADR responde la pregunta de entrevista más común: **"¿por qué usaste X y no Y?"**. Formato: contexto → opciones → decisión → consecuencias.

## ADR-001 · Event Hubs (protocolo Kafka) para las ventas POS
- **Contexto:** 40 tiendas envían ventas todo el día; Operaciones quiere alertas de stock cada 15 min (P1) y los POS no pueden quedar bloqueados si el destino está lento.
- **Opciones:** (a) archivos cada hora en ADLS; (b) Kafka propio (en VMs/AKS); (c) Confluent Cloud; (d) **Azure Event Hubs con API Kafka**.
- **Decisión:** (d). Habla protocolo Kafka (el código es Kafka estándar, portable a Confluent/MSK), es administrado (sin brokers que mantener) y cuesta ~0,03 USD/hora en Standard con 1 TU.
- **Consecuencias:** sin productor idempotente → hay que deduplicar (INC-02). Retención máxima 7 días en Standard → bronze es la copia de largo plazo. Basic NO sirve (no tiene Kafka).

## ADR-002 · Micro-batch cada 15 min (`availableNow`) en vez de streaming 24/7
- **Opciones:** stream continuo; **availableNow disparado por Airflow**; batch diario.
- **Decisión:** availableNow cada 15 min en horario comercial. Mismo código de Structured Streaming (checkpoint, dedup, exactly-once efectivo) con cómputo serverless que se apaga entre corridas.
- **Consecuencias:** latencia ≤15 min (alcanza para P1). Si el negocio pidiera segundos, se cambia solo el trigger.

## ADR-003 · Databricks + Delta Lake + Unity Catalog como plataforma de procesamiento
- **Opciones:** Synapse Spark; Microsoft Fabric; **Azure Databricks**; Snowflake.
- **Decisión:** Databricks: streaming + batch + SQL + IA en un lugar, Delta (MERGE, time travel), Unity Catalog (permisos, linaje), y es lo más pedido en avisos de Azure DE en la región. Fabric es la alternativa natural en Azure (ver proyecto de la serie con Fabric).
- **Consecuencias:** costo por DBU → serverless + jobs cortos + trial de 14 días para el laboratorio.

## ADR-004 · Secretos en Key Vault; identidades administradas donde se pueda
- Databricks lee secretos con un secret scope respaldado por Key Vault; la VM de Airflow y Databricks acceden a ADLS con **identidad administrada / Access Connector** (sin claves).
- Pendiente consciente: Event Hubs y Azure SQL usan SAS/usuario por simplicidad del laboratorio; el paso siguiente es Entra ID (sin secretos). Está documentado en INC-04.

## ADR-005 · Airflow en una VM con Docker (y no ADF / Workflows de Databricks)
- **Contexto:** desde el **1/1/2026 Azure no permite crear Airflow administrado en Data Factory** (Workflow Orchestration Manager). Además Airflow es de lo más pedido en avisos.
- **Opciones:** Databricks Workflows solo; ADF Pipelines; Astronomer (Astro); Airflow en Fabric; **Airflow propio en VM**.
- **Decisión:** VM B2ms con docker compose (LocalExecutor) + auto-apagado: barato (~0,08 USD/h) y te obliga a entender scheduler, triggerer, base de metadatos y conexiones. En una empresa grande elegirías Astronomer/MWAA/Fabric.
- **Consecuencias:** sos responsable de parches y backups de esa VM (riesgo aceptado en un laboratorio).

## ADR-006 · dbt para gold (y no más notebooks)
- Gold es lógica de negocio en SQL que deben poder leer los analistas. dbt aporta `ref()` (orden automático), tests, snapshots SCD2, documentación y linaje, y corre igual contra DuckDB (CI gratis) y Databricks.
- Alternativa: Lakeflow Declarative Pipelines (ex DLT) → excelente para bronze/silver; para gold de negocio dbt es el estándar de la industria (analytics engineering).

## ADR-007 · Calidad: cuarentena + tests en dos capas
- Silver aparta filas inválidas a `*_quarantine` (no las borra, no las deja pasar). Gold tiene tests dbt (unique, not_null, relationships, conciliación). `dbt build` frena modelos dependientes si un test falla.

## ADR-008 · IA: agente con herramientas sobre metadatos reales + AI Functions en SQL
- **Agente de operaciones:** tool-calling con 5 herramientas de solo lectura (no SQL libre). LLM vía Model Serving (pago por token). Evaluación con `ai/eval_cases.json`.
- **AI Functions** (`ai_analyze_sentiment`, `ai_classify`) dentro de dbt, incremental para no reprocesar historia (costo).
- Descartado: RAG sobre documentos (no hay un problema de negocio que lo pida en este proyecto; sí en AndesSalud).
