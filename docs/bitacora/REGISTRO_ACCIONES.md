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
