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
