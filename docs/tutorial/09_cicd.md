# 09 · CI/CD con GitHub Actions

## El flujo de un cambio (como en cualquier empresa)
```
rama fix/xxx ─► Pull Request ─► ci.yml (lint + tests + pipeline local + DAGs) ─► revisión ─► merge a main
                                                                                           │
                                         deploy.yml: bundle deploy dev ─► aprobación ─► bundle deploy prod
```

## `ci.yml` (en cada PR, gratis, sin credenciales)
1. `ruff` (estilo y bugs comunes) · 2. `pytest` · 3. pipeline local E2E + `dbt build` en DuckDB · 4. import de DAGs.
**Por qué sin nube en CI:** rápido (≈4 min), gratis, y un fork o un PR de alguien externo no puede tocar tus recursos.

## `deploy.yml` (al mergear)
- Secrets del repo: `DATABRICKS_HOST`, `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET` (service principal).
- *Settings → Environments → prod → Required reviewers*: nadie despliega a prod sin aprobación.

## Paso a paso
1. *Settings → Branches → Add rule* para `main`: **Require status checks** (`ci / test`) + **Require PR**.
2. Cargá los secrets (*Settings → Secrets and variables → Actions*).
3. Hacé un cambio chico en una rama → PR → mirá CI en verde → merge → aprobá prod.
> En este laboratorio el deploy a prod se hizo desde Cloud Shell con `bash infra/databricks/deploy_bundle.sh prod` (mismo comando que corre el workflow). Evidencia: `docs/evidencia/inc01_v2_test_rojo_antes_del_fix.txt` → `..._tests_verdes_despues_del_fix.txt` y el deploy en A-011.

💥 `Error: default auth: cannot configure default credentials` → faltan los secrets o están mal nombrados.
