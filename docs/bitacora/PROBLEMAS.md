# PROBLEMAS

### P-01 · 2026-12-05 · F3 · La alerta de presupuesto no se crea por CLI
- **Síntoma:** el bloque 2 de `deploy.sh` mostró `(crear la alerta desde el portal: Cost Management → Budgets)`: `az consumption budget create` falló (el script oculta el error con `2>/dev/null` para no frenar el despliegue).
- **Hipótesis:** el comando de presupuesto a nivel resource group requiere que el proveedor `Microsoft.Consumption` esté registrado y que el grupo tenga historial de costos; además la CLI de consumo está en preview.
- **Solución aplicada:** crear el presupuesto desde el portal (Camino A en A-004).
- **Por qué así:** la alerta de gasto es una protección, no puede depender de un comando en preview. En la v2 se crea con Bicep/Terraform (`Microsoft.Consumption/budgets`), que es estable.
- **Lección:** un `2>/dev/null` hace que un script "no falle", pero esconde el problema: siempre imprimir el aviso (como hace el script) y verificar.

### P-02 · 2026-12-05 · F3 · `deploy.sh` se corta al crear el event hub
- **Síntoma (mensaje exacto):**
  `ERROR: (RequestJsonDeserializationFailure) Failed to deserialize input. Got error message: Required property 'cleanupPolicy' not found in JSON. Path 'properties.retentionDescription'`
  📸 `docs/img/f3_03_error_eventhub_cleanuppolicy.png`
- **Primera hipótesis (descartada):** permisos o proveedor `Microsoft.EventHub` sin registrar → no: el namespace se había creado bien, falló solo el event hub.
- **Causa raíz:** la API de Event Hubs cambió: cuando se pasa `--retention-time`, ahora exige también la política de limpieza (`Delete` = borrar por tiempo, o `Compact` = quedarse con el último mensaje por clave).
- **Solución:** agregar `--cleanup-policy Delete` (commit "fix(infra): cleanup-policy en event hub").
- **Por qué Delete y no Compact:** las ventas son eventos (cada uno cuenta), no un "estado actual por clave". Compact borraría ventas viejas de la misma tienda.
- **Problema secundario detectado:** el script usa un sufijo aleatorio; re-ejecutarlo crearía un segundo storage. Se agregó el aviso del `SUFFIX` y se re-ejecutó con `SUFFIX=17202`.
- **Va al tutorial como:** 💥 Error común del capítulo 04.

### P-03 · 2026-12-05 · F3 · La región no acepta servidores de Azure SQL nuevos
- **Síntoma:** `ERROR: (RegionDoesNotAllowProvisioning) Location 'East US 2' is not accepting creation of new Windows Azure SQL Database servers at this time.` 📸 `docs/img/f3_04_error_sql_region.png`
- **Causa raíz:** restricción de capacidad de Microsoft en esa región para suscripciones nuevas/pay-as-you-go. No es un error nuestro ni de permisos.
- **Opciones:** (1) mover TODO a otra región; (2) **solo Azure SQL a otra región**; (3) pedir habilitación a soporte (tarda días).
- **Decisión:** (2) variable `SQL_LOCATION` (por defecto `eastus`). Mover todo implicaba recrear storage y Event Hubs ya creados.
- **Costo/impacto:** transferencia entre regiones de EE.UU. es mínima para unos MB por día; latencia irrelevante para una carga incremental.
- **🎤 Entrevista:** "¿Qué hacés si una región no tiene capacidad?" → parametrizar la región por servicio, y en producción definir región primaria + alternativa desde el diseño.
- **Segundo intento (nuevo error):** `(InvalidResourceLocation) The resource 'sql-andesretail-17202' already exists in location 'eastus2'`. El intento fallido dejó registrado el servidor (en estado fallido) en eastus2, y el nombre de un servidor SQL es único: no se puede reusar en otra región.
- **Solución:** permitir otro nombre (`SQL_SRV=sql-andesretail-17202-eus`). El servidor fallido no cobra y se va con el borrado del resource group.
- **Lección:** un `create` fallido en Azure puede dejar un recurso "fantasma". Antes de re-ejecutar, mirar el resource group (`az resource list -g $RG -o table`).
- **Tercer intento:** East US también rechazó (`RegionDoesNotAllowProvisioning`). Patrón: restricción de capacidad que afecta a varias regiones para esta suscripción.
- **Solución definitiva:** el script prueba una lista de regiones en orden (`SQL_LOCATION` + `SQL_FALLBACK_LOCATIONS`) y usa la primera que acepta, mostrando el código de rechazo de cada una. Así el despliegue no depende de la suerte con una región.

### P-04 · 2026-12-05 · F3 · `keys list` pide un parámetro "obligatorio" que sí se pasó
- **Síntoma:** `ERROR: the following arguments are required: --name/--authorization-rule-name` 📸 `docs/img/f3_05_error_authorization_rule_name.png`
- **Causa raíz:** en `authorization-rule create` el alias corto `-n` funciona, pero en `authorization-rule keys list` y `keys renew` NO existe: el nombre largo es obligatorio. Misma familia de comandos, distinta interfaz.
- **Solución:** usar `--authorization-rule-name` en `deploy.sh`, en el script de caos de INC-04 y en el runbook.
- **Verificación previa agregada:** antes de re-ejecutar, se revisaron con `--help` los parámetros de los pasos que faltaban (Key Vault, VM, roles) para no descubrirlos de a uno.
- **Lección:** cuando un script falla repetidamente por la CLI, conviene validar todos los comandos pendientes con `--help` en lugar de corregir de a un error por corrida.

### P-05 · 2026-12-05 · F3 · `The specified vault: kv-andesretail-17202 already exists`
- **Causa:** a diferencia de `az group create` o `az storage account create`, `az keyvault create` (y la creación de workspace, access connector y VM) **no es re-ejecutable**: si el recurso existe, falla.
- **Solución:** patrón `az X show ... || az X create ...` en esos pasos → el script se vuelve idempotente y se puede correr las veces que haga falta.
- **🎤 Entrevista:** idempotencia no es solo para pipelines de datos: también para scripts de infraestructura. Por eso en empresas se usa Terraform/Bicep (comparan el estado deseado con el real).

### P-06 · 2026-12-05 · F3 · `SkuNotAvailable`: no hay capacidad para la VM B2ms en East US 2
- **Síntoma:** `The requested VM size for resource 'Following SKUs have failed for Capacity Restrictions: Standard_B2ms' is currently not available in location 'eastus2'.` 📸 `docs/img/f3_06_error_vm_capacity.png`
- **Causa:** restricción de capacidad de Microsoft (igual que P-03, ahora para Compute). Es frecuente con tamaños baratos (serie B) en regiones muy pedidas.
- **Solución:** el script prueba combinaciones región × tamaño (B2ms → B2as_v2 → D2as_v5; eastus2 → centralus → eastus). `az vm list-skus -l <región> --size Standard_B --output table` muestra restricciones antes de intentar.
- **Patrón que aparece:** tercer error de capacidad del día → en la arquitectura se documenta "región primaria + alternativa" (D-03).

### P-07 · 2026-12-05 · F3 · (detectado en revisión) la regla de firewall de la VM usaría la IP de Cloud Shell
- **Problema:** `curl ifconfig.me` dentro de Cloud Shell devuelve la IP del contenedor de Cloud Shell, no la de tu casa → no podrías abrir Airflow.
- **Solución:** variable `MY_IP` con tu IP pública real (la ves entrando a ifconfig.me en tu navegador).
- **Origen:** error de la IA (IA-04), detectado al revisar el script antes de que llegara a ejecutarse.

### P-08 · 2026-12-05 · F3 · El mail de los avisos salió como `live.com#...@gmail.com`
- **Síntoma:** el guardián de costos mostró `mails a live.com#<mi-mail>@gmail.com`.
- **Causa:** con una cuenta Microsoft personal (no corporativa), `az account show --query user.name` devuelve el nombre de usuario "invitado" con el prefijo `live.com#`. Ese texto no es un mail válido → los avisos no llegarían.
- **Detección:** leyendo la salida del script (no hubo error: el sistema aceptó el valor). Un error silencioso es peor que uno ruidoso.
- **Solución:** quitar el prefijo con `sed 's/.*#//'`, y corregir en caliente el Action Group y el presupuesto.
- **Origen:** IA-05.

### P-09 · 2026-12-05 · F3 · `.env.azure: line 5: ConnectionString: unbound variable`
- **Causa:** el archivo de variables se generó sin comillas. Al hacer `source`, bash interpreta `$ConnectionString` como una variable (y las connection strings de Event Hubs traen `;`, que bash toma como fin de comando).
- **Solución:** todos los valores entre comillas simples (`KEY='valor'`), que bash no interpreta. Se corrigió el archivo ya generado con `sed` y el generador del archivo en `deploy.sh`.
- **Lección:** cualquier valor con caracteres especiales (`$ ; & #`) en archivos `.env` va entre comillas simples.

### P-10 · 2026-12-05 · F3 · `setup_uc.sh` termina sin hacer nada (CLI de Databricks no instalada)
- **Síntoma:** imprime `▶ 0/7 CLI de Databricks` y vuelve al prompt sin error visible; luego `databricks: command not found`.
- **Causa:** el instalador oficial (`install.sh`) intenta escribir en `/usr/local/bin` con sudo; en Cloud Shell no hay sudo y falló en silencio. Con `set -e` el script cortó sin mensaje claro.
- **Solución:** descargar el binario del release de GitHub a `~/bin` (sin sudo). Versión instalada: v1.30.0. Autenticación sin token: la CLI toma tu sesión de `az` (`databricks current-user me` devolvió tu usuario).
- **Lección:** los instaladores "curl | sh" asumen permisos de administrador; en entornos administrados (Cloud Shell, Codespaces corporativos) conviene el binario directo.

### P-11 · 2026-12-05 · F3 · `when --json flag is specified, no positional arguments are allowed`
- **Causa:** en la CLI de Databricks, si pasás `--json`, todos los datos van en el JSON; el nombre del scope no puede ir además como argumento.
- **Solución:** `databricks secrets create-scope --json '{"scope":"andes-kv", ...}'`. Pasos 1-3 (credencial, external locations, catálogos) ya habían quedado OK: el script es re-ejecutable.

### P-12 · 2026-12-05 · F3 · El script corta en el paso 5 sin mensaje (aunque el warehouse SÍ se creó)
- **Causa:** se buscaba el ID con `grep -o '"id":"...'`, pero la CLI devuelve JSON con espacios (`"id": "..."`). `grep` no encontró nada → código de salida 1 → `set -e` cortó el script en silencio. Peor: en la re-ejecución, como "no encontraba" el warehouse, habría creado otro (costo duplicado).
- **Verificación:** `databricks warehouses list -o json | jq ...` → `wh-andes RUNNING 2X-Small` (creado una sola vez).
- **Solución:** leer JSON con `jq` (`select(.name=="wh-andes") | .id`), nunca con grep.
- **Lección:** JSON se parsea con un parser. Y `set -e` + pipes puede cortar sin explicar: conviene un `trap 'echo "falló en la línea $LINENO"' ERR`.

### P-13 · 2026-12-05 · F3 · `the job to run does not define job parameters; specifying job parameters is not allowed`
- **Causa:** `andes_setup` pasaba `catalog` como `base_parameters` de la TAREA. `bundle run --params` solo acepta parámetros del JOB.
- **Diferencia (para entrevista):** parámetros de job = se definen una vez y se pueden sobreescribir al ejecutar (los ven todas las tareas); `base_parameters` = fijos de una tarea. Para elegir dev/prod al ejecutar → parámetros de job.
- **Solución:** `parameters: [{name: catalog, ...}]` a nivel job.

### P-14 · 2026-12-05 · F3 · Job `andes_setup` falla: `UC_METASTORE_STORAGE_ROOT_URL_NOT_FOUND_WITH_DEFAULT_STORAGE`
- **Mensaje:** `Metastore storage root URL does not exist. Default Storage is enabled in your account. You can use the UI to create a new catalog using Default Storage, or please provide a storage location for the catalog.`
- **Diagnóstico:** `databricks jobs list-runs --job-id <id> --limit 1 --expand-tasks` → `get-run-output <run_id_de_la_tarea>` (el error está en la TAREA, no en el run del job: primer intento devolvió `invalid RUN_ID: null` por no expandir tareas).
- **Causa:** el notebook también hacía `CREATE CATALOG ... ` sin ubicación. Los workspaces nuevos no tienen almacenamiento raíz de metastore: todo catálogo necesita `MANAGED LOCATION` (o Default Storage creado desde la UI).
- **Solución:** una sola responsabilidad por pieza: `setup_uc.sh` crea catálogos con su ubicación en ADLS (`--storage-root`); el notebook solo crea esquemas, volumen y tablas.
- **🎤 Entrevista:** "¿Dónde guarda los datos una tabla managed en Unity Catalog?" → en la managed location del esquema, si no la del catálogo, si no la del metastore; acá definimos la del catálogo por entorno (`lakehouse/dev`, `lakehouse/prod`).

### P-15 · 2026-12-05 · F3 · INC-06 apareció SOLO, sin provocarlo: Azure SQL "not currently available"
- **Mensaje:** `(40613, b"Database 'andes_ecommerce' on server 'sql-andesretail-17202-centralus...' is not currently available. Please retry the connection later.")` 📸 `docs/img/f3_09_inc06_real_sql_pausada.png`
- **Contexto:** la base se creó y quedó sin uso durante la configuración de Databricks → se auto-pausó (oferta gratis, auto-pause 60 min / o recién creada). El generador falló en `seed`.
- **Diagnóstico:** el código 40613 = base no disponible temporalmente (pausada / despertando / failover). Es transitorio.
- **Solución:** `SqlSink._wait_until_online()`: hasta 6 intentos con 20 s de espera, SOLO para el error 40613; cualquier otro error falla de inmediato.
- **Valor para el portafolio:** el runbook INC-06 se escribió antes de que pasara; acá ocurrió de verdad y el runbook sirvió. Es la mejor historia para "contame un incidente".

### P-16 · 2026-12-05 · F3 · `seed` tarda una eternidad sin mostrar nada
- **Síntoma:** después de que la base despertó, el comando quedó minutos sin salida.
- **Causa:** carga de 20.000 clientes con `executemany` = una ida y vuelta de red por fila, contra una base en **otra región** (Central US) desde Cloud Shell. Latencia × 20.000.
- **Solución:** INSERT multi-fila en lotes de 300 (límite de 2.100 parámetros de SQL Server) + log de progreso.
- **Lección para entrevista:** en cargas a bases remotas, el costo dominante es la latencia por viaje, no el volumen. Agrupar (batching) es la primera optimización.

### P-17 · 2026-12-05 · F3 · `bronze_pos` escribe los datos y DESPUÉS falla: `TypeError: unsupported operand type(s) for +: 'int' and 'NoneType'`
- **Síntoma:** el job mostró `Rows written 3460` pero la tarea quedó "Waiting for retry" 📸 `docs/img/f3_11_streaming_bronze_reintento.png`. Error obtenido con `databricks jobs get-run-output <task_run_id>`.
- **Causa:** el conteo de filas `sum(p.get("numInputRows", 0) ...)`. En compute serverless (Spark Connect) algunas entradas de `recentProgress` traen `numInputRows = None`: `get(..., 0)` solo aplica el default si la clave NO existe.
- **Impacto real:** ninguno en datos (Delta + checkpoint ya habían confirmado las 3.459 ventas; el reintento no las duplica porque el checkpoint avanzó). Pero el job quedaba en rojo y `ops.pipeline_runs` registraba FAILED por un bug de observabilidad, no de datos.
- **Solución:** `rows_from(query)` en `_common.py`, que normaliza `None` y objetos.
- **Lección:** el código de métricas/logs también se rompe y también tiene que testearse; y `dict.get(k, default)` no protege contra valores `None`.

### P-18 · 2026-12-05 · F3 · `silver_pos` registra 0 filas aunque escribió 3.459
- **Detección:** consulta a `ops.pipeline_runs` vs conteo real (`silver.pos_sales_lines = 3459`). 📸 `docs/img/f3_12_conteos_y_ops_pipeline_runs.png`
- **Causa:** el contador era un `dict` local modificado dentro de `foreachBatch`. En serverless (Spark Connect) la función corre en el servidor, no en el proceso del notebook: el dict local nunca cambia.
- **Solución:** contar en las tablas destino lo escrito desde el inicio de la corrida (`ingest_ts >= started`).
- **Observación relacionada (no es bug):** `bronze_ecommerce_jdbc` leyó 20.300 filas en las dos corridas. Todo el seed tenía menos de 10 minutos, y el **solapamiento** de 10 min del watermark lo vuelve a traer. Silver quedó bien (300 pedidos) porque el MERGE es idempotente: es exactamente el escenario para el que existe.

### P-19 · 2026-12-05 · F3 · `dbt build` en Databricks: 3 errores (stg_products, stg_stores, stg_reviews) y 21 modelos salteados
- 📸 `docs/img/f3_13_dbt_databricks_faltan_maestros.png`
- **Causa 1 (diseño):** en local, `local_pipeline.py` armaba `silver.stores` y `silver.products` desde el generador; en la nube nadie ingería los archivos de maestros que el generador SÍ deja en `landing/maestros/`. El pipeline local "tapaba" un hueco del pipeline real.
- **Causa 2 (datos):** todavía no hubo pedidos entregados → no hay reseñas → no existía `silver.reviews`.
- **Por qué dbt salteó 21 modelos:** `dbt build` no construye lo que depende de un modelo fallido. Comportamiento deseado: nada a medio construir llega a gold.
- **Solución:** Auto Loader también ingiere `maestros/tiendas` y `maestros/productos`; silver los publica como foto más reciente; `silver.reviews` se crea vacía con esquema si aún no hay datos.
- **Lección:** que el entorno local pase no garantiza que la nube pase; las diferencias entre ambos (acá, de dónde salen los maestros) son una fuente clásica de errores.

### P-20 · 2026-12-05 · F3 · Airflow en la VM: `dag-processor` reiniciándose en loop
- **Diagnóstico:** `az vm run-command invoke ... --scripts "docker compose ps"` → `dag-processor restarting`; luego `docker compose logs dag-processor` → `PermissionError: [Errno 13] Permission denied: '/opt/airflow/logs/dag_processor'`. 📸 `docs/img/f3_17_airflow_vm_permission_denied.png`
- **Causa:** la carpeta `logs` montada como volumen no existía; Docker la creó como **root**, pero dentro del contenedor Airflow corre como usuario **50000**.
- **Solución:** crearla y darle dueño 50000 antes de levantar (`cloud-init` y `configure_vm.sh`). Es el error más común de Airflow con docker compose (la guía oficial lo resuelve con `AIRFLOW_UID`).
- **Cómo se diagnosticó sin SSH:** `az vm run-command` ejecuta comandos en la VM desde Cloud Shell (no hace falta abrir el puerto 22).

### P-21 · 2026-12-05 · F3 · El agente de IA diagnosticó mal una falla real
- **Pregunta:** "¿Qué procesos corrieron hoy, cuáles fallaron y por qué?" 📸 `docs/img/f3_18_agente_v1_diagnostico_incorrecto.png`
- **Lo que hizo bien:** usó `failed_runs` y reportó los dos jobs fallidos con el mensaje de error exacto (`TypeError ... 'int' and 'NoneType'`).
- **Lo que hizo mal:** citó el runbook INC-04 (credencial de Event Hubs rotada) y recomendó revisar Key Vault. La causa real era un bug de conteo (P-17). Además respondió "qué corrió" mirando solo las fallas.
- **Causa raíz:** la herramienta `runbook` buscaba la palabra en TODO el archivo; el agente buscó por nombre de job (`bronze_pos_stream`), que aparece en el runbook de credenciales. El LLM confió en esa coincidencia.
- **Solución:** (1) la búsqueda solo mira la sección de síntoma/diagnóstico; (2) regla nueva: buscar por fragmento del mensaje de error y citar runbook solo si coincide; si no, "error sin runbook: abrir incidente"; (3) usar `runs_summary` para "qué corrió"; (4) caso de evaluación nuevo con este escenario real.
- **🎤 Entrevista:** "¿Tu agente alucina?" → sí lo vi pasar con un caso real: no inventó datos, pero hizo una inferencia equivocada por una herramienta mal diseñada. Se arregló en la herramienta y se agregó a la evaluación.
- **Resultado después del arreglo (misma pregunta, mismos datos):** lista los 5 procesos que corrieron (usó `runs_summary`), identifica los 2 fallidos con su error y concluye "no hay un runbook que describa este error → abrir un incidente nuevo". Buscó el runbook por el texto del error, no por el job. 📸 `docs/img/f3_19_agente_v2_diagnostico_correcto.png`

### P-22 · 2026-12-05 · F3 · Airflow 3 en la VM: toda tarea falla sin log (`Invalid auth token: Signature verification failed`)
- **Síntoma:** `andes_daily` en rojo; la tarea `esperar_stock_wms` falló 2 intentos y la UI no muestra log. `docker compose logs scheduler` → `airflow.sdk.api.client.ServerResponseError: Invalid auth token: Signature verification failed`. 📸 `docs/img/f3_20_airflow_jwt_error.png`
- **Causa:** en Airflow 3 las tareas hablan con el api-server ("Execution API") usando tokens JWT. Si no se configura un secreto compartido, **cada contenedor genera uno aleatorio**: el scheduler firma con uno y el api-server valida con otro.
- **Solución:** `AIRFLOW__API_AUTH__JWT_SECRET`, `AIRFLOW__API__SECRET_KEY` y `AIRFLOW__CORE__FERNET_KEY` iguales en todos los servicios, generados una vez por `configure_vm.sh` en `.env` (permisos 600). El compose falla al arrancar si faltan (`${VAR:?}`), en vez de fallar silenciosamente en cada tarea.
- **Lección:** novedad de Airflow 3 (arquitectura con Task SDK). Error típico al pasar de Airflow 2 a 3.
- **Segundo intento:** `configure_vm.sh` terminó sin escribir los secretos y docker compose dijo `required variable AIRFLOW_JWT_SECRET is missing a value`. El `${VAR:?}` cumplió su función (frenó en vez de arrancar mal). La causa: `get()` usa `grep`, que devuelve error si no encuentra la clave → con `set -euo pipefail` el script se cortó en silencio (mismo patrón que P-12). Solución: `|| true` dentro de `get()`.

### P-23 · 2026-12-05 · F3 · La contraseña de Airflow cambia cada vez que se recrean los contenedores
- **Síntoma:** después del arreglo de P-22, el login daba "error de credenciales" con la contraseña anterior y también con la que se había leído un momento antes.
- **Causa:** SimpleAuthManager guarda la contraseña generada en un archivo DENTRO del contenedor. Al recrearlo (`compose up` con cambios de configuración) se pierde y se genera otra.
- **Solución:** `AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_PASSWORDS_FILE` apuntando a un volumen (`infra/airflow/auth/`, permisos 700, en .gitignore). La contraseña se genera una vez y sobrevive a reinicios. El login sigue activo.
- **Lección:** todo estado que importa (contraseñas, logs, base de datos) tiene que vivir en un volumen, no dentro del contenedor.

### P-24 · 2026-12-05 · F3 · Corrida manual de `andes_daily`: `UndefinedError: 'ds' is undefined`
- **Síntoma:** con P-22 resuelto, la tarea ya arrancaba y mostraba log, pero fallaba al renderizar `{"prefix": "wms/stock/{{ ds }}/"}`. 📸 `docs/img/f3_21_airflow_ds_undefined.png`
- **Causa:** cambio de Airflow 3. Una corrida disparada a mano puede no tener `logical_date`, y entonces `ds` (que se deriva de ella) no existe. En Airflow 2 siempre existía.
- **Primer intento (falló):** `{{ (logical_date or run_after) | ds }}` → `UndefinedError: 'logical_date' is undefined`. En una corrida manual Airflow 3 no define la variable suelta (ni siquiera como None).
- **Solución:** `{{ (dag_run.logical_date or dag_run.run_after) | ds }}`: el objeto `dag_run` siempre existe y sus atributos también. Las corridas programadas siguen usando su fecha lógica y las manuales usan el momento en que se pidieron.
- **Lección:** un DAG que solo se probó con el scheduler puede romperse la primera vez que alguien lo lanza a mano en un incidente, justo cuando más se lo necesita. Probar los dos caminos.

### P-25 · 2026-12-05 · F3 · `batch_databricks`: "Using basic auth… `login` must be present"
- **Síntoma:** el sensor ya encontraba el archivo (verde), pero el operador de Databricks fallaba al instante intentando autenticación básica. 📸 `docs/img/f3_22_airflow_conn_vacia.png`
- **Causa:** la sesión de Cloud Shell se reinició; `DATABRICKS_TOKEN` se había exportado a mano en la sesión anterior y no estaba en `.env.azure`. `configure_vm.sh` recreó la conexión `databricks_default` **con la contraseña vacía**, y sin token el provider cae a usuario/contraseña.
- **Solución:** guardas `${VAR:?}` al principio del script (falla antes de tocar nada) y el token guardado en `.env.azure` (fuera de git).
- **Lección:** un script de configuración que acepta valores vacíos "funciona" y deja el problema para la primera corrida. Validar entradas al principio.

### P-26 · 2026-12-05 · F3 · `dbt source freshness` sale con código 2 y log vacío
- **Síntoma:** Databricks prod en verde, pero la tarea dbt fallaba en 1 segundo: `Command exited with return code 2`, sin una sola línea de dbt. 📸 `docs/img/f3_24_airflow_dbt_rc2.png`
- **Diagnóstico:** correr el mismo comando a mano dentro del contenedor tampoco imprimía nada. Entonces revisé el entorno en vez del SQL: `id` → uid 50000; `ls -ld` → la carpeta del proyecto es de root; `touch x` → Permission denied. dbt necesita crear `logs/` y `target/` en la carpeta del proyecto y muere antes de poder loguear el error.
- **Solución:** `DBT_LOG_PATH=/tmp/dbt/logs` y `DBT_TARGET_PATH=/tmp/dbt/target` en el entorno de las tareas. No di permisos de escritura sobre el repo: el código montado tiene que ser de solo lectura para el orquestador.
- **De paso:** la tarea `resumen` usaba `ctx['ds']`, que tampoco existe en corridas manuales (mismo origen que P-24). Corregida antes de que fallara.
- **Lección:** "error sin mensaje" casi siempre es entorno (permisos, PATH, variables), no lógica. Reproducir a mano con el mismo usuario.

### P-27 · 2026-12-05 · F3 · `dbt source freshness` en prod: tabla inexistente + orders STALE (¡el control funcionó!)
- **Síntoma:** con dbt ya corriendo, freshness devolvió `ERROR` en `silver.pos_sales_lines` (Database Error: no existe en `andes_prod`) y `ERROR STALE` en `silver.orders`. El callback de alertas avisó: "🔴 AndesRetail | DAG andes_daily · tarea dbt_source_freshness falló".
- **Causa:** no era un bug del pipeline sino del despliegue. El job de streaming solo se había corrido en **dev**; en prod nunca llegaron ventas POS. Y no había pedidos nuevos de e-commerce hoy, así que `updated_at` tenía horas.
- **Solución:** generar 200 pedidos nuevos en Azure SQL y ~1.460 ventas POS en Event Hubs, correr `andes_streaming_15min` en prod (SUCCESS) y relanzar el DAG.
- **Lección:** este es exactamente el caso para el que existe `freshness` antes de `dbt build`: sin él, dbt habría construido gold "en verde" con datos viejos y Comercial habría decidido con el reporte de ayer. Deploy ≠ datos: después de desplegar a prod hay que verificar que cada fuente realmente esté llegando.

### P-28 · 2026-12-05 · F3 · `silver.orders` sigue STALE con pedidos recién creados: zonas horarias mezcladas
- **Síntoma:** después de cargar 200 pedidos nuevos y correr el batch, freshness seguía en `ERROR STALE`. POS ya daba PASS.
- **Diagnóstico:** consulté `max(updated_at)` en `andes_prod.silver.orders` → `14:01Z`, con `current_timestamp()` = `17:16Z`. Los pedidos se habían creado a las 17:01 UTC. **Exactamente 3 horas** = el desfase de Argentina. 📸 `docs/img/f3_25_orders_3h.png`
- **Causa:** la app de e-commerce graba `created_at`/`updated_at` con la hora local (`datetime.now(ART)` sin zona) en columnas `DATETIME2`, mientras que la tabla `customers` de la MISMA base usa `SYSUTCDATETIME()`. Spark lee `DATETIME2` como UTC → todos los pedidos "parecen" 3 horas más viejos. Con `error_after: 2h`, siempre STALE.
- **Por qué no se veía antes:** en dev nadie miraba la frescura; y en los reportes diarios 3 horas no cambian el día... salvo los pedidos entre 21:00 y 00:00, que caían en el día siguiente. **Bug latente de ventas por día.**
- **Solución:** no somos dueños de la app de e-commerce → el contrato se documenta y silver normaliza a UTC (`to_utc_timestamp(col, 'America/Argentina/Buenos_Aires')`) para pedidos y reseñas. Bronze y el watermark quedan en la convención de origen (comparar peras con peras). Migración única para lo ya cargado: `databricks/migrations/2026_12_05_p28_orders_utc.sql`.
- **Lección:** toda columna de fecha de una fuente necesita respuesta a "¿en qué zona horaria está?". Si la fuente no la guarda, se decide UNA vez en la capa silver y se escribe.

### P-29 · 2026-12-05 · F5 · INC-04 provocado: el comando del runbook falló por una variable vacía
- **Contexto:** INC-04 provocado de verdad (clave rotada desde el portal). Airflow en rojo; el agente de IA diagnosticó bien y citó el runbook.
- **Síntoma:** al seguir el paso 5 del runbook al pie de la letra: `argument --vault-name: expected one argument`. 📸 `docs/img/f5_12_inc04_runbook_variable_vacia.png`
- **Causa:** el runbook usaba `$KV`, pero `.env.azure` define `KEYVAULT`. El runbook nunca se había ejecutado; se había escrito "de memoria".
- **Solución:** `$KEYVAULT` en el runbook. Un runbook no está terminado hasta que alguien lo ejecuta en un incidente (o en un simulacro, como este).
- **Otro hallazgo del simulacro:** Airflow y hasta la página de la corrida en Databricks solo dicen *"An unexpected error occurred"*. El error real (`SaslAuthenticationException: Invalid SASL PLAIN password`) está en la salida de la celda. Por eso el notebook guarda `str(e)` en `ops.job_runs`: es lo que lee el agente de IA, y por eso pudo diagnosticar sin entrar a la UI.

### P-30 · 2026-12-05 · F5 · Simulacro INC-01 v2: el proveedor ahora manda `pvp` → 28 precios en cuarentena
- **Contexto:** el alias del INC-01 original (`precio_lista_ars`) ya estaba en el código, así que repetirlo no probaba nada. Para un simulacro real: un drift que el código NO conoce (`--drift v2`, columna `pvp`).
- **Tropiezo previo (mío):** el primer archivo salió con el drift viejo. En el generador, `a.drift and prv == "PRV03"` devuelve `True` en lugar de `"v2"`; en Python `and` devuelve el último operando evaluado. 📸 `f5_19`.
- **Detección:** `andes_daily` → `batch_databricks` en rojo: *"Task silver_batch failed"*. 📸 `f5_21`
- **Diagnóstico (runbook INC-01, SQL Editor):** cuarentena = `PRV03 · precio_nulo · 28` (📸 `f5_22`) y `_rescued_data = {"pvp":"2797.99",...}` (📸 `f5_23`). **Ningún dato perdido** y gold siguió mostrando el último precio bueno.
- **Arreglo, en el orden del runbook:** 1) test que reproduce el caso, que falla primero (`docs/evidencia/inc01_v2_test_rojo_antes_del_fix.txt`); 2) `"pvp"` en `PRICE_ALIASES`; 3) 8/8 tests verdes; 4) deploy del bundle a prod; 5) reprocesar el día.

### P-31 · 2026-12-05 · F7 · Después del teardown quedó vivo el grupo administrado de Databricks
- **Síntoma:** `rg-andesretail-lab` se borró bien, pero 45 minutos después seguía existiendo `databricks-rg-dbw-andesretail-*` con 3 recursos: el storage interno, un Event Grid System Topic y el access connector de Unity Catalog. 📸 `f7_15`
- **Causa:** el grupo que crea Databricks se limpia de forma asíncrona y no siempre termina. Algunos recursos que Unity Catalog crea ahí (el access connector y el topic del storage) quedan huérfanos.
- **Solución:** borrarlo a mano una vez que el workspace ya no existe. Ahí el *deny assignment* desaparece y el borrado funciona en ~1 min.
- **Lección para el teardown:** no alcanza con borrar el grupo principal. Hay que verificar la lista final de grupos. Lo agregué al capítulo 11 del tutorial.
