# Registro de acciones (F3 · ejecución en Azure)

> Cada acción que cambia algo, en orden. Camino A = portal (manual). Camino B = código. Ver METODO_ANDES.md §11.

### A-001 · F3 · Crear el repositorio en GitHub
- **Dónde:** github.com (Claude con Chrome) · 2026-12-05
- **Por qué:** la VM de Airflow descarga el código desde GitHub (cloud-init) y CI/CD corre desde acá.
- **Camino A — Portal:** github.com → **+** → *New repository* → Owner: tu cuenta · Name: `andesretail-data-ai-engineering` · Description · **Public** · sin README/.gitignore/licencia (el repo ya los trae) → *Create repository*.
- **Camino B — Código:** `gh repo create andesretail-data-ai-engineering --public --description "..." --source . --push`
- **Por qué público:** es portafolio y la VM puede clonarlo sin credenciales. (Repo privado = hay que darle un token a la VM: más seguro, más pasos.)
- **Verificación:** `git ls-remote https://github.com/MauricioGarcia98/andesretail-data-ai-engineering` responde.
- **Cómo deshacer:** Settings → Danger zone → Delete repository.
- **Costo:** 0.

### A-002 · F3 · Abrir Azure Cloud Shell (Bash)
- **Dónde:** portal.azure.com → ícono `>_` de la barra superior → **Bash**.
- **Por qué:** trae la CLI `az` ya instalada y logueada con tu cuenta; tu PC solo necesita el navegador.
- **Detalle:** la sesión se abrió en modo *efímero* ("no files will persist beyond your current session"): si se cierra, se pierde `.env.azure` → descargarlo apenas se genera (Manage files → Download).
- **Verificación:** `az account show --query "{suscripcion:name, estado:state}" -o table` → `Azure subscription 1 · Enabled`.

### A-003 · F3 · Registrar proveedores y ejecutar `deploy.sh`
- **Camino B (el usado):**
  ```bash
  for p in Microsoft.Databricks Microsoft.EventHub Microsoft.Sql Microsoft.KeyVault Microsoft.Storage \
           Microsoft.Compute Microsoft.Network Microsoft.Consumption; do az provider register --namespace $p -o none; done
  git clone https://github.com/MauricioGarcia98/andesretail-data-ai-engineering.git
  cd andesretail-data-ai-engineering && bash infra/azure/deploy.sh 2>&1 | tee deploy.log
  ```
  `tee deploy.log` guarda la salida completa: es evidencia y sirve para diagnosticar si algo falla.
- **Camino A (portal):** Subscriptions → tu suscripción → *Resource providers* → buscar cada uno → *Register*. Los recursos se crean uno por uno (A-005 en adelante documenta cada uno en el portal).

### A-004 · F3 · Resultado del despliegue (después de 7 correcciones)
- **Qué quedó:** 16 recursos en `rg-andesretail-lab` 📸 `docs/img/f3_07_resource_group_creado.png`
  - East US 2: storage `stadesretail17202`, Event Hubs `evh-andesretail-17202` (tópico `pos-sales`, 4 particiones, 72 h), Key Vault `kv-andesretail-17202`, Databricks `dbw-andesretail` (trial), Access Connector `ac-andesretail`, VM `vm-airflow` (**Standard_D2as_v7**, 2 vCPU / 8 GB), guardián de costos.
  - Central US: Azure SQL `sql-andesretail-17202-centralus/andes_ecommerce` (oferta gratis).
- **Comando final usado:**
  ```bash
  SUFFIX=17202 SQL_LOCATION=centralus MY_IP=<tu IP pública> \
  VM_SIZES='Standard_D2as_v7 Standard_D2ds_v6 Standard_DS2_v2' VM_LOCATIONS='eastus2 centralus' \
  bash infra/azure/deploy.sh 2>&1 | tee deploy.log
  ```
- **Verificación:** `az resource list -g rg-andesretail-lab -o table` · portal → Resource groups → `rg-andesretail-lab`.
- **Camino A (portal), un recurso por vez:** cada bloque de `deploy.sh` equivale a un asistente del portal (*Create a resource* → Storage account / Event Hubs / SQL Database / Key vault / Azure Databricks / Virtual machine). Los valores de cada campo son los parámetros del comando correspondiente, explicados en el tutorial cap. 04.

### A-005 · F3 · Guardián de costos: tope de 10 USD por proyecto
- **Camino B:** `RG=rg-andesretail-lab AMOUNT=10 bash infra/azure/budget_guard.sh`
- **Camino A:**
  1. *Automation Accounts* → Create → nombre `aa-guard-andesretail-lab`, mismo RG → Identity: System assigned.
  2. RG → *Access control (IAM)* → Add role assignment → **Contributor** → Managed identity → la cuenta de Automation.
  3. Automation → *Runbooks* → Create → PowerShell → pegar el script (Connect-AzAccount -Identity; Remove-AzResourceGroup) → Publish → *Webhooks* → Add (copiar la URL: se muestra una sola vez).
  4. *Monitor → Alerts → Action groups* → Create → acción Email + acción Webhook (URL del paso 3).
  5. *Cost Management → Budgets* → Add → scope: el RG → 10 USD mensual → alertas 50/80/100% real y 100% pronosticado → en la de 100% real, seleccionar el action group.
- **Verificación:** `az rest --method get --url .../Microsoft.Consumption/budgets/tope-10usd?api-version=2023-05-01 --query properties.amount` → `10.0`.
- **Cómo deshacer:** borrar el presupuesto y la cuenta de Automation (o todo el RG al final).
- **Costo:** Automation Basic incluye 500 min/mes gratis; presupuesto y action group sin costo (los mails son gratis).

### A-006 · F3 · Configurar Databricks (Unity Catalog, secretos, warehouse) y desplegar jobs
- **Camino B:** `bash infra/databricks/setup_uc.sh` (desde Cloud Shell; la CLI usa tu sesión de `az`).
- **Camino A (UI de Databricks):**
  1. *Catalog* → ⚙ → **Credentials** → Create → Azure Managed Identity → pegar el ID del Access Connector → `cred_andesretail`.
  2. **External locations** → Create → `landing` = `abfss://landing@<storage>.dfs.core.windows.net/` y `lakehouse` = `abfss://lakehouse@...` → Test connection.
  3. *Catalog* → **+ → Create catalog** → `andes_dev` con storage location `abfss://lakehouse@.../dev` (ídem `andes_prod` → `/prod`).
  4. Key Vault (portal) → IAM → **Key Vault Secrets User** para la app *AzureDatabricks*. Luego en Databricks abrir `https://<workspace>#secrets/createScope` → `andes-kv` + DNS + Resource ID.
  5. *SQL Warehouses* → Create → Serverless · 2X-Small · auto stop 10 min.
  6. Jobs: se despliegan desde el bundle (`databricks bundle deploy -t dev`). Mostrar en el video que en la UI dicen **"Managed by Declarative Automation Bundles"** (no se editan a mano).
- **Verificación:** 📸 `f3_08_databricks_andes_setup_fallo_y_exito.png`, `f3_15_unity_catalog_gold.png`.

### A-007 · F3 · Cargar las fuentes con el generador (desde Cloud Shell)
- **Comando:** `python -m andes_gen seed` · `files --date <d>` (3 días) · `ecommerce --orders 300` · `pos --minutes 3 --tps 3`
- **Resultado:** 20.000 clientes en Azure SQL, 21 archivos en landing (precios + stock), 300 pedidos, **3.459 ventas POS en Event Hubs (0 errores de entrega)**. 📸 `f3_10_generador_fuentes_azure.png`
- **Camino A para ver los datos:** Event Hubs → `pos-sales` → *Metrics* (Incoming Messages) · Storage → Containers → `landing` · SQL database → *Query editor* → `SELECT COUNT(*) FROM dbo.customers`.

### A-008 · F3 · Ejecutar los jobs y dbt en dev
- **UI:** Jobs & Pipelines → ▶ en `andes_streaming_15min` y `andes_daily_batch` (GIF `andesretail_f3_jobs_databricks_y_linaje.gif`).
- **CLI:** `databricks bundle run -t dev andes_daily_batch` · `databricks bundle run -t dev andes_streaming_15min`
- **dbt:** `DATABRICKS_TOKEN=$(databricks tokens create --lifetime-seconds 28800 -o json | jq -r .token_value) dbt build --target dev` → **PASS=28 ERROR=0** 📸 `f3_14_dbt_databricks_ok.png`
- **Conteos reales:** bronze.pos_events_raw 3.459 = silver.pos_sales_lines 3.459 (sin duplicados) · silver.orders 300 · supplier_prices 447 · stock_daily 7.200. 📸 `f3_12_conteos_y_ops_pipeline_runs.png`
- **Linaje automático de Unity Catalog:** 📸 `f3_16_linaje_fct_sales.png`

## A-009 · 2026-12-05 · Airflow en la VM → Databricks prod → dbt prod, de punta a punta
**Objetivo:** que `andes_daily` corra completo contra prod como lo haría a las 05:00.
**Camino B (código), en orden:**
1. `git push` de los arreglos → en la VM: `az vm run-command invoke ... "cd /opt/andes && git pull && bash infra/airflow/configure_vm.sh"` (secretos compartidos P-22, contraseña persistente P-23, validación de entradas P-25).
2. Token de Databricks para Airflow (7 días, con aprobación): `databricks tokens create --lifetime-seconds 604800` → `.env.azure` (fuera de git).
3. Datos del día: `python -m andes_gen files --date 2026-12-05` (archivo WMS que espera el sensor), `ecommerce --orders 200`, `pos --minutes 2`.
4. Prod sin streaming (P-27): `databricks jobs run-now <andes_streaming_15min>` → SUCCESS.
5. Zonas horarias (P-28): `bash infra/databricks/run_sql.sh andes_prod databricks/migrations/2026_12_05_p28_orders_utc.sql` (y dev) + `bash infra/databricks/deploy_bundle.sh prod`.
6. `airflow dags trigger andes_daily` → **5/5 en verde al primer intento, 2 min 35 s**.
**Camino A (portal/UI):** Airflow → DAG `andes_daily` → botón **Trigger** → vista de grafo; cada caja abre su log. Databricks → Jobs & Pipelines → `andes_daily_batch` → la corrida lanzada por Airflow.
**Evidencia:** 📸 `f3_20` (JWT) → `f3_21` (`ds`) → `f3_22` (conexión vacía) → `f3_23` (deferred) → `f3_24` (dbt rc=2) → `f3_25` (3 h de desfase) → `f3_26` (todo verde) → `f3_27` (historial: 6 rojas, 1 verde). GIF: `andesretail_f3_airflow_andes_daily_verde.gif`.
**Costo de llegar acá:** 7 corridas, 7 problemas (P-22 a P-28). Ninguno era "de Airflow" en sentido estricto: secretos, permisos, entorno, datos y zonas horarias.

## A-010 · 2026-12-05 · Simulacro INC-04: credencial de Event Hubs rotada (de punta a punta)
**Objetivo:** probar detección → diagnóstico con IA → arreglo → recuperación, en prod y con evidencia.

| Paso | Camino A (portal / UI) | Camino B (código) | 📸 |
|---|---|---|---|
| 1. Provocar | Portal → Resource groups → `rg-andesretail-lab` → `evh-andesretail-*` → **Settings › Shared access policies** → `databricks-listen` → **Regenerate primary key** → **Yes** | `bash scripts/chaos/inc04_rotate_eventhubs_key.sh` | f5_01 a f5_05 |
| 2. Detectar | Airflow → `andes_pos_15min` → **Trigger** → la tarea queda *up_for_retry* | `airflow dags trigger andes_pos_15min` | f5_06 a f5_08 |
| 3. Ver el error real | En el log de Airflow, link "View run status" → Databricks → tarea `bronze_pos` → bajar hasta la celda en rojo | `databricks jobs get-run <run_id>` | f5_09, f5_10 |
| 4. Diagnosticar con IA | — | `cd ai && python -m ops_agent.agent "El streaming de ventas POS de prod está en rojo..."` → usó `failed_runs` + `runbook("SaslAuthentication")` → INC-04 | f5_11 |
| 5. Arreglar | Key Vault → Secrets → `eventhubs-listen-connection-string` → **+ New Version** (pegando la *Primary connection string* de la política) | `CONN=$(az eventhubs namespace authorization-rule keys list ... --query primaryConnectionString -o tsv)` + `az keyvault secret set --vault-name $KEYVAULT ...` (el valor nunca se muestra en pantalla) | f5_12 a f5_14 |
| 6. Verificar | Airflow → intento 1 ✗ → intento 2 ✓, sin redeploy | — | f5_15 |
| 7. Dejar como estaba | Airflow → toggle del DAG → pausado (si no, corre cada 15 min y gasta) | `airflow dags pause andes_pos_15min` | — |

**Tiempo de punta a punta:** ~15 min (detección 3 min, diagnóstico IA 40 s, arreglo 1 min, recuperación 7 min).
**Pérdida de datos:** ninguna. Event Hubs retiene 7 días y el checkpoint retomó desde el último offset.
**GIFs:** `andesretail_inc04_1_rotacion_clave_portal.gif`, `andesretail_inc04_2_airflow_rojo_y_error_real_databricks.gif`, `andesretail_inc04_3_fix_keyvault_y_recuperacion.gif`.
**Cómo deshacer:** no aplica (el estado final es el sano). **Costo:** ~2 corridas serverless extra (centavos).

## A-011 · 2026-12-05 · Simulacro INC-01 v2: el proveedor cambia la columna de precio a `pvp`
| Paso | Camino A (portal / UI) | Camino B (código) | 📸 |
|---|---|---|---|
| 1. Provocar | — (lo hace "el proveedor") | `python -m andes_gen files --date 2026-12-06 --drift v2` | — |
| 2. Ver el archivo | Portal → Storage accounts → `stadesretail*` → **Storage browser** → Blob containers → `landing` → buscar por prefijo `proveedores/precios/2026-12-06/PRV03` → **Edit** | `az storage fs file list -f landing --path proveedores/precios/2026-12-06 ...` | f5_20 |
| 3. Detectar | Airflow → `andes_daily` → `batch_databricks` rojo (*silver_batch failed*) | `airflow dags trigger andes_daily` | f5_21 |
| 4. Diagnosticar | Databricks → **SQL Editor** → compute `wh-andes` → queries del runbook (cuarentena y `_rescued_data`) | `bash infra/databricks/run_sql.sh ...` | f5_22, f5_23 |
| 5. Arreglar | — | test que reproduce el caso (rojo) → `"pvp"` en `PRICE_ALIASES` → `pytest` 8/8 → `git push` → `bash infra/databricks/deploy_bundle.sh prod` | evidencia/*.txt |
| 6. Reprocesar y verificar | Airflow → Trigger `andes_daily` → `batch_databricks` ✓ · SQL: cuarentena = 0, PRV03 = 28 precios | — | f5_24 |

**Nota honesta:** en esa corrida, `dbt_source_freshness` quedó en rojo por OTRA razón, y era la correcta: el simulador de tiendas llevaba horas apagado, así que POS y pedidos estaban de verdad viejos (> 2 h). Freshness está para eso. No lo "arreglé" apagando el control; queda documentado.
**GIF publicable (enmascarado):** `docs/gifs/inc01_proveedor_cambia_columna.gif`. **Costo:** 2 corridas batch serverless + warehouse 2X-Small unos minutos (centavos).

## A-012 · 2026-12-05 · Dashboard AI/BI "Ventas y quiebres" + Genie sobre gold de prod
**Camino B (código):** `bash dashboards/deploy_dashboard.sh andes_prod`. Genera el JSON (`dashboards/generar_dashboard.py`), **prueba cada dataset contra el warehouse** (si alguno falla o viene vacío, no despliega), crea o actualiza el dashboard y lo publica. Es idempotente: si ya existe, lo actualiza sin cambiar el link.
**Camino A (UI):** Databricks → Dashboards → Create dashboard → Data: `agg_daily_sales` + `dim_store` / `stock_alerts` → Canvas: 4 counters, 4 barras/torta, 1 tabla → Publish. Genie: botón ✨ "Ask Genie" en cualquier widget.
**Iteración real (por qué hubo v2):** en la v1 el counter de Tickets no renderizaba (formato `number` con abreviación) y la línea "venta por hora" dibujaba una recta engañosa, porque el simulador corrió en ráfagas en 3 horas. Una regla que me llevo: si el dato no cuenta una historia honesta, el gráfico no va. Lo reemplacé por "venta por formato de tienda". 📸 `f7_00` → `f7_01`.
**Hallazgos de negocio que muestra:** Frescos vende más pero con ~20 % de margen; Perfumería tiene el mejor margen (38 %); e-commerce ya es el "formato" más grande; 82 quiebres de stock con ARS 189 mil/día en riesgo.
**Costo:** warehouse 2X-Small mientras se consulta (auto-stop 10 min).

## A-013 · 2026-12-05 · Teardown: borrar todo el laboratorio (con confirmación del dueño)
**Camino A (portal):** Resource groups → `rg-andesretail-lab` → **Delete resource group** → el portal lista **18 recursos** (16 visibles + 2 ocultos: la base `master` y el apagado automático de la VM) → escribir el nombre → **Delete** → confirmar otra vez. 📸 `f7_11` a `f7_13`.
**Camino B (código):** `bash infra/azure/teardown.sh` (pide escribir el nombre para confirmar y hace `az group delete --no-wait`).
**Verificación:** que no quede `rg-andesretail-lab` ni el grupo administrado `databricks-rg-dbw-andesretail-*` (Azure lo borra al borrar el workspace). Key Vault queda en *soft delete* 90 días, sin costo; para reutilizar el nombre: `az keyvault purge`.
**Costo:** el portal mostraba USD 0,11 al borrar, pero Azure informa con 24-72 h de demora (la VM y Databricks serverless aparecen después). Estimado del día completo: ~USD 2-5 (VM ~8 h, Event Hubs, warehouse y jobs serverless). Hay que verificar el número real a las 48 h; el tope de 10 USD nunca se acercó.
**Antes de borrar:** todo capturado, el código en GitHub y el token de Databricks muere con el workspace.
**Verificación 2026-12-05 20:26 (ART):** `rg-andesretail-lab` **borrado** (📸 `f7_14`). El grupo administrado `databricks-rg-dbw-andesretail-*` seguía existiendo con 3 recursos: storage interno del workspace, un Event Grid System Topic y el access connector de Unity Catalog (📸 `f7_15`). Azure lo limpia de forma asíncrona después de borrar el workspace. Mientras exista, el storage cobra centavos por día. Si no desaparece solo: `az group delete -n databricks-rg-dbw-andesretail-<sufijo> --yes`, que una vez borrado el workspace ya no tiene el bloqueo (deny assignment).
**Cierre 2026-12-05 21:16 (ART):** el grupo administrado de Databricks **no se borró solo** después de 45 minutos. Con la confirmación del dueño lo borré desde el portal (Delete resource group → 3 recursos → nombre → Delete → confirmar). El bloqueo ya no estaba, así que tardó ~1 min. Resultado: solo queda `NetworkWatcherRG`, que Azure crea por defecto y es gratis. **Azure en cero para este proyecto.** 📸 `f7_16_azure_en_cero.png`
