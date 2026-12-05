# 05 · Databricks y Unity Catalog

## Paso 1 · Entrar al workspace
Portal → `dbw-andesretail` → **Launch Workspace**. El tier *Trial* da DBUs Premium gratis por 14 días desde que se crea: ⚠️ **creá el workspace recién cuando tengas todo listo** (capítulos 01-03 hechos).

## Paso 2 · Credencial de almacenamiento y External Location
**Por qué:** Unity Catalog necesita permiso para leer `landing` en ADLS. En vez de pegar una clave del storage (que da acceso a TODO y no caduca), usamos el **Access Connector** (identidad administrada con rol solo sobre ese storage).

Catalog → ⚙ → **Credentials → Create credential** → *Azure Managed Identity* → pegá `ACCESS_CONNECTOR_ID` de `.env.azure` → nombre `cred_andesretail`.

Luego **External locations → Create**:
| Nombre | URL | Credencial |
|---|---|---|
| `landing` | `abfss://landing@<storage>.dfs.core.windows.net/` | `cred_andesretail` |
| `lakehouse` | `abfss://lakehouse@<storage>.dfs.core.windows.net/` | `cred_andesretail` |

Botón **Test connection** → todo en verde.
💥 `PERMISSION_DENIED: ... does not have READ FILES` → el Access Connector no tiene el rol en el storage (bloque 8 de deploy.sh) o falta esperar la propagación.

![Catálogo andes_prod en Unity Catalog](../img/f6_04_databricks_catalogo_andes_prod.png)
*Catalog Explorer → `andes_prod`: esquemas bronze / silver / gold / ops creados por `andes_setup`.*

## Paso 3 · Catálogos dev y prod
SQL Editor:
```sql
CREATE CATALOG IF NOT EXISTS andes_dev  MANAGED LOCATION 'abfss://lakehouse@<storage>.dfs.core.windows.net/dev';
CREATE CATALOG IF NOT EXISTS andes_prod MANAGED LOCATION 'abfss://lakehouse@<storage>.dfs.core.windows.net/prod';
```
Después ejecutá el job `andes_setup` (capítulo 06) que crea esquemas, volumen de checkpoints y tablas de `ops` en cada catálogo.

## Paso 4 · Secret scope respaldado por Key Vault
**Por qué:** los notebooks leen `dbutils.secrets.get("andes-kv", ...)` y Databricks busca el valor en Key Vault en el momento. Si rotás un secreto en Key Vault, no hay que tocar Databricks (INC-04).

Abrí `https://<tu-workspace>#secrets/createScope` (URL oculta, no hay botón en el menú):
- Scope name: `andes-kv` · Manage principal: *All workspace users* (laboratorio)
- DNS name: `KEYVAULT_URI` · Resource ID: `KEYVAULT_ID` (de `.env.azure`)

En Key Vault → **Access control (IAM)** → rol **Key Vault Secrets User** para la aplicación *AzureDatabricks*.
💥 `Secret does not exist with scope: andes-kv` → el nombre del scope no coincide. 💥 `PERMISSION_DENIED ... Key Vault` → falta ese rol.

## Paso 5 · SQL Warehouse para dbt y el agente
**SQL Warehouses → Create → Serverless, 2X-Small, auto stop 10 min**. Copiá *Connection details → HTTP path* a `DATABRICKS_HTTP_PATH`.
💰 Auto stop 10 min = si nadie consulta, no cobra.

## Paso 6 · Token / service principal
- Para vos (dev): **Settings → Developer → Access tokens** (90 días máx).
- Para CI/CD y Airflow: **service principal** (Settings → Identity → Service principals) con OAuth secret. 🎤 *"¿Por qué no tu token personal en Airflow?"* → si te vas de la empresa, se rompe producción; y tu token tiene TODOS tus permisos.
