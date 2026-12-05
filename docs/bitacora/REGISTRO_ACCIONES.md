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
