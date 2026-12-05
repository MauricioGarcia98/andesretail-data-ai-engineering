# Banco de preguntas de entrevista — AndesRetail Data/AI Engineering

> Respuestas basadas en ESTE proyecto. Practicalas en voz alta: la idea es contar decisiones, no recitar definiciones.

## Arquitectura y decisiones
1. **Contame el proyecto en 1 minuto.** Retail de 40 tiendas + e-commerce; 4 fuentes (POS en tiempo real por Event Hubs/Kafka, Azure SQL, archivos de proveedores y WMS en ADLS); medallion en Databricks con Unity Catalog; gold en dbt; Airflow orquesta; CI/CD con GitHub Actions y bundles; agente de IA de operaciones; 6 incidentes reproducibles con runbooks.
2. **¿Por qué Kafka/Event Hubs y no archivos?** Las alertas de stock necesitan minutos; además desacopla las cajas del pipeline (si Databricks cae, los eventos esperan 3-7 días).
3. **¿Por qué no streaming continuo?** El negocio necesita 15 min; `availableNow` da la misma semántica a una fracción del costo.
4. **¿Por qué medallion?** Reprocesar desde bronze sin depender de la fuente; contratos claros por capa.
5. **¿Por qué dbt si ya tenés Spark?** Gold es lógica de negocio en SQL: tests, docs, linaje, revisión por analistas; corre en DuckDB para CI.
6. **¿Por qué Airflow y no Databricks Workflows?** Orquestación transversal (dbt, sensores de archivos, alertas) en un solo lugar; Workflows sería válido si todo viviera en Databricks.
7. **¿Por qué una VM para Airflow?** ADF Managed Airflow no admite nuevas instancias desde 2026; VM barata con auto-apagado; en empresa elegiría Astronomer/MWAA.
8. **¿Cómo separás dev y prod?** Catálogos distintos en Unity Catalog, targets de bundle y de dbt, despliegue a prod solo por CI/CD con aprobación.
9. **¿Qué cambiarías con 100x de datos?** Más particiones en Event Hubs, liquid clustering ya está, cluster dedicado para el stream, dbt incremental en más modelos, Premium/Dedicated de Event Hubs.
10. **¿Qué es Unity Catalog y qué te aporta?** Gobierno: permisos por catálogo/esquema, linaje automático, nombres de 3 niveles, external locations con identidades administradas.

## Streaming y Kafka
11. **¿Qué es una partición y por qué la key es store_id?** Unidad de paralelismo y de orden; con key = tienda, los eventos de una tienda quedan ordenados.
12. **¿At-least-once / exactly-once?** Event Hubs entrega al menos una vez; logro efecto exactly-once con checkpoint + MERGE por event_id.
13. **¿Qué guarda el checkpoint?** Offsets procesados y estado (dedup). Borrarlo implica reprocesar o perder datos.
14. **¿Qué es el watermark en streaming?** Cuánto espero eventos tardíos y cuánto estado retengo; usé 2 h para el dedup.
15. **¿Por qué `dropDuplicatesWithinWatermark` y no `dropDuplicates`?** Este último guarda estado infinito → OOM.
16. **¿Qué pasa si el job estuvo caído 2 días?** Retoma desde el checkpoint; `maxOffsetsPerTrigger` limita cada micro-batch; si se superó la retención, `failOnDataLoss=false` + alerta y reproceso.
17. **¿Por qué falla `org.apache.kafka...PlainLoginModule` en Databricks?** Las clases están sombreadas: `kafkashaded.`.

## Batch, incremental y calidad
18. **¿Cómo hacés la carga incremental desde Azure SQL?** Watermark sobre `updated_at` con solapamiento de 10 min; watermark se actualiza después de escribir; silver con MERGE.
19. **¿Por qué updated_at y no created_at?** Para capturar cambios de estado (paid → delivered, cancelaciones).
20. **¿Qué es idempotencia y dónde la aplicás?** Mismo resultado si corre 2 veces: MERGE en silver, replaceWhere/overwrite en stock, unique_key en dbt.
21. **¿Cómo manejás schema drift?** Auto Loader con rescue, mapa de alias versionado, cuarentena + alerta (INC-01).
22. **¿Qué hacés con datos malos?** Cuarentena (no se borran ni pasan), tarea roja, ticket a la fuente, remediación aprobada.
23. **¿Qué tests de dbt tenés?** unique/not_null/relationships/accepted_values, no-negativos, conciliación con Finanzas, freshness de fuentes.
24. **¿Qué es un snapshot SCD2?** Historia de cambios de precio con validez desde/hasta, para margen histórico.
25. **¿Cómo manejás datos tardíos?** Agrupo por event_ts; fct_sales incremental con lookback de 3 días + merge.

## Orquestación
26. **catchup=False, ¿por qué?** El job procesa todo lo pendiente; correr N veces atrasadas solo cuesta.
27. **Sensor poke vs reschedule.** Reschedule libera el worker mientras espera.
28. **¿Qué es deferrable?** La tarea espera en el triggerer sin ocupar worker (Databricks tarda minutos).
29. **¿Cómo hacés backfill?** `airflow dags backfill` / UI Backfills; posible porque todo es idempotente.
30. **¿Error típico de horarios?** start_date sin tz → cron en UTC.

## Operación e incidentes
31. **Contame un incidente.** (Usar INC-04 o INC-01 con el formato síntoma → impacto → diagnóstico → causa → fix → prevención.)
32. **¿Cómo te enterás de una falla antes que el usuario?** on_failure callbacks, email del job, freshness de dbt, agente de IA, frescura en ops.pipeline_runs.
33. **¿Reintentar siempre?** Solo errores transitorios (pausa de base, red); permanentes (credencial) → fallar rápido.
34. **¿Qué es un postmortem sin culpables?** Foco en el sistema y la prevención, no en la persona.

## Seguridad y costos
35. **¿Dónde están los secretos?** Key Vault + secret scope; identidades administradas para ADLS.
36. **¿Cómo rotás una clave sin cortar el servicio?** Dos claves: actualizo Key Vault con la secundaria, verifico, regenero la primaria.
37. **¿Cuánto costó?** ~3-6 USD: serverless, auto-stop, VM con auto-apagado, SQL gratis, trial de Databricks; borrado total con un script.

## IA
38. **¿Qué hace tu agente?** Responde sobre corridas/fallas/frescura/incidentes con 5 herramientas de solo lectura sobre metadatos reales y cita runbooks.
39. **¿Por qué no SQL libre?** Seguridad, costo, alucinaciones; herramientas acotadas y auditables.
40. **¿Cómo lo evaluaste?** Casos versionados con herramienta esperada y contenido esperado; tests del loop con un cliente falso; temperatura 0.
41. **¿AI Functions en un pipeline, no es caro?** Incremental: solo filas nuevas; se mide costo por corrida.
42. **¿Qué mejorarías?** Identidades Entra ID para Event Hubs y SQL, Terraform, alertas a Teams, Lakehouse Monitoring, CDC nativo en Azure SQL.
