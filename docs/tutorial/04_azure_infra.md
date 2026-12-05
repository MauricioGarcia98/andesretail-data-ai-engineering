# 04 · Infraestructura en Azure

> 📸 Las capturas del portal de este capítulo se toman al ejecutar el laboratorio en tu suscripción (quedan marcadas con 📸).

## Qué se crea y por qué (todo dentro de un único resource group)
| Recurso | Nombre | Para qué | 💰 |
|---|---|---|---|
| Resource group | `rg-andesretail-lab` | contenedor de todo; borrarlo borra todo | 0 |
| Storage ADLS Gen2 | `stadesretail<nº>` | `landing` (archivos que llegan) y `lakehouse` (tablas Delta) | centavos |
| Event Hubs Standard | `evh-andesretail-<nº>` | broker Kafka para ventas POS | ~0,03 USD/h |
| Azure SQL (gratis) | `sql-andesretail-<nº>/andes_ecommerce` | base del e-commerce | 0 (100.000 vCore-s/mes) |
| Key Vault | `kv-andesretail-<nº>` | todos los secretos | centavos |
| Databricks (Trial) | `dbw-andesretail` | procesamiento | DBUs gratis 14 días |
| Access Connector | `ac-andesretail` | identidad de Databricks para leer ADLS sin claves | 0 |
| VM B2ms | `vm-airflow` | Airflow | ~0,08 USD/h (se apaga sola 23:59) |

## Paso 1 · Abrir Cloud Shell y clonar el repo
Portal → ícono `>_` → **Bash** (la primera vez te pide crear un storage para tu `$HOME`: aceptá).
```bash
git clone https://github.com/<tu-usuario>/andesretail-data-ai-engineering.git
cd andesretail-data-ai-engineering
```
**Por qué Cloud Shell:** ya trae `az` instalado y logueado con tu cuenta. Tu PC solo necesita un navegador.

## Paso 2 · Ejecutar el despliegue
```bash
bash infra/azure/deploy.sh
```
Tarda 10-15 minutos (Databricks y la VM son los lentos). Leé `deploy.sh` mientras corre: cada bloque explica su porqué. Puntos clave:
- **`--hns true`** en el storage: sin esto es Blob común y Spark/Delta no puede renombrar carpetas de forma atómica.
- **Dos políticas de Event Hubs** (`generator-send`, `databricks-listen`): privilegio mínimo. Si se filtra la clave del generador, solo pueden *enviar*, no leer las ventas.
- **`--use-free-limit --free-limit-exhaustion-behavior AutoPause`**: Azure SQL nunca te cobra; si se agota la cuota, se pausa (INC-06).
- **Rol "Storage Blob Data Contributor"** para tu usuario: ser *Owner* de la suscripción NO da permiso sobre los *datos*.

Al final se genera `.env.azure` con las conexiones. ⚠️ **Nunca** lo subas a git.

💥 **Errores comunes**
| Mensaje | Causa | Solución |
|---|---|---|
| `StorageAccountAlreadyTaken` | el nombre del storage es global en todo Azure | `SUFFIX=12345 bash infra/azure/deploy.sh` |
| `AuthorizationPermissionMismatch` al escribir en ADLS | el rol de datos no se propagó aún | esperar 2-5 min |
| `Forbidden` al crear secretos en Key Vault | RBAC tarda en propagar | el script espera 30 s; si falla, re-ejecutar ese bloque |
| `QuotaExceeded ... standardBSFamily` | tu suscripción no tiene cuota para B2ms en esa región | `LOCATION=eastus bash ...` o pedir aumento de cuota |
| `az databricks: command not found` | falta la extensión | `az extension add -n databricks` |

📸 *Resource group con los 8 recursos creados.*

## Paso 3 · Conectar tu Codespace a Azure
```bash
az login --use-device-code       # te da un código; lo ingresás en microsoft.com/devicelogin (sirve hasta desde el celular)
# copiá .env.azure desde Cloud Shell (descargalo con el botón "Manage files → Download") al Codespace
set -a; source .env.azure; set +a
```
**Firewall de Azure SQL:** Codespaces cambia de IP. Agregá la actual cada vez que abras el Codespace:
```bash
az sql server firewall-rule create -g $RG -s $SQL_SRV -n codespace --start-ip-address $(curl -s ifconfig.me) --end-ip-address $(curl -s ifconfig.me)
```
💥 `Cannot open server ... requested by the login. Client with IP address 'x.x.x.x' is not allowed` → justo esto.

## Paso 4 · Encender las fuentes
```bash
cd generator
python -m andes_gen seed                          # tablas + clientes en Azure SQL, maestros en ADLS
python -m andes_gen files                         # precios y stock de hoy en landing
python -m andes_gen run --hours 3 --tps 2         # ventas POS + pedidos en loop (dejalo corriendo)
```
💥 `SaslAuthenticationException` desde el generador → `KAFKA_SASL_PASSWORD` debe ser la connection string de **generator-send** completa (empieza con `Endpoint=sb://`), y el usuario literal `$ConnectionString`.

📸 *Event Hubs → pos-sales → Metrics: Incoming Messages subiendo.*
📸 *Storage → landing → proveedores/precios/<fecha>/ con los 7 CSV.*
