# Tutorial AndesRetail · Data/AI Engineering — Índice y conceptos

> Para alguien que **no sabe nada**. Cada paso dice **qué** hacés, **por qué** así y **por qué no** de otra forma. Si un paso no te queda claro, no avances: este proyecto lo vas a defender en entrevistas.

## Cómo leer este tutorial
| Recuadro | Significa |
|---|---|
| ⚠️ **Cuidado** | algo que rompe cosas o cuesta plata |
| 💥 **Error común** | mensaje exacto + causa + solución |
| 💰 **Costo** | cuánto sale ese recurso |
| 🎤 **Entrevista** | pregunta que te van a hacer sobre esto |
| 📸 | captura real de pantalla |

## Índice
| # | Capítulo | Dónde corre | Costo |
|---|---|---|---|
| 01 | [Preparar cuentas y Codespaces](01_preparar_cuentas.md) | navegador | 0 |
| 02 | [El generador de datos](02_generador.md) | Codespaces | 0 |
| 03 | [Pipeline local completo: Spark + dbt + Airflow](03_pipeline_local.md) | Codespaces | 0 |
| 04 | [Infraestructura en Azure](04_azure_infra.md) | Azure Cloud Shell | ~0,15 USD/h |
| 05 | [Databricks y Unity Catalog](05_databricks_unity_catalog.md) | portal Databricks | trial |
| 06 | [Jobs con Asset Bundles](06_jobs_bundle.md) | Codespaces → Databricks | trial |
| 07 | [Airflow en la VM](07_airflow_vm.md) | VM Azure | ~0,08 USD/h |
| 08 | [IA: agente de operaciones y AI Functions](08_ia.md) | Databricks | centavos |
| 09 | [CI/CD con GitHub Actions](09_cicd.md) | GitHub | 0 |
| 10 | [Operar: romper y arreglar (6 incidentes)](10_incidentes.md) | todo | — |
| 11 | [Borrar todo y cerrar el proyecto](11_borrar_todo.md) | Cloud Shell | 0 |

## Tarjetas de concepto (leelas antes de empezar)

**Pipeline de datos.** Cadena de pasos que lleva datos desde donde nacen (una caja de supermercado) hasta donde se usan (un dashboard), limpiándolos en el camino. Como una planta potabilizadora: el agua entra turbia, pasa por filtros, sale apta para tomar.

**Batch vs streaming.** *Batch*: procesás un lote cada tanto (todo el día de ayer, a las 5 AM). *Streaming*: procesás eventos a medida que llegan. No es "mejor" uno u otro: depende de qué tan rápido el negocio necesita el dato y cuánto quiere pagar.

**Kafka / Event Hubs.** Un "buzón" ordenado e inmutable donde los productores (cajas) dejan mensajes y los consumidores (Databricks) los leen a su ritmo. Desacopla: si Databricks se cae, las cajas siguen vendiendo y los mensajes esperan.
- **Tópico** (`pos-sales`): una categoría de mensajes. En Event Hubs se llama *event hub*.
- **Partición:** el tópico se divide en N filas paralelas. El orden se garantiza solo dentro de una partición → por eso la *key* es `store_id`.
- **Offset:** número de posición de un mensaje en su partición. "Hasta dónde leí" = el offset.
- **At-least-once:** cada mensaje llega **al menos** una vez (puede llegar dos). De ahí los duplicados.

**Data Lake (ADLS Gen2).** Disco infinito y barato en la nube para archivos. Gen2 = con carpetas reales y permisos (necesario para Spark).

**Delta Lake.** Formato de tabla sobre archivos Parquet que agrega transacciones (ACID), `MERGE`, historial (*time travel*). Es lo que convierte un lago de archivos en un *lakehouse*.

**Medallion (bronze/silver/gold).** Tres niveles de calidad. Bronze = crudo; silver = limpio; gold = listo para negocio. Si algo sale mal en silver, reprocesás desde bronze sin pedirle nada a la fuente.

**Checkpoint.** Archivo donde Spark Streaming anota qué offsets ya procesó. Si el job se reinicia, sigue desde ahí. Borrarlo = reprocesar todo (o perder datos si el broker ya los borró).

**Watermark.** Dos usos distintos (¡no confundir!): (1) en streaming, "cuánto tiempo espero eventos tardíos / cuánto estado guardo"; (2) en cargas incrementales, "el último `updated_at` que ya cargué".

**Idempotencia.** Correr un proceso 2 veces deja el mismo resultado que correrlo 1 vez. Es LA propiedad que hace seguro reintentar.

**Orquestador (Airflow).** El "director de orquesta": decide qué corre, cuándo, en qué orden, reintenta y avisa si algo falla. No procesa datos él mismo.

**DAG.** *Directed Acyclic Graph*: el diagrama de tareas y dependencias de un proceso (sin ciclos: A→B→C, nunca C→A).

**dbt.** Herramienta para escribir transformaciones como `SELECT`s versionados en git, con tests y documentación. "Software engineering para SQL".

**Unity Catalog.** El "catastro" de Databricks: qué tablas existen, quién puede verlas, de dónde vienen (linaje). Nombres de 3 partes: `catalogo.esquema.tabla`.

**CI/CD.** *Integración continua*: cada cambio se testea solo. *Despliegue continuo*: si pasa, se publica solo. Nadie copia notebooks a mano a producción.

**Agente de IA.** Un LLM que, además de responder, puede **usar herramientas** (funciones tuyas) para buscar datos reales antes de contestar.
