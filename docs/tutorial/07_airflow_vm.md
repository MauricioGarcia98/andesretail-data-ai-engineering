# 07 · Airflow en la VM de Azure

## Por qué una VM (contexto 2026)
Data Factory dejó de permitir crear Airflow administrado el 1/1/2026 (Microsoft empuja a Fabric). Las opciones reales hoy: Astronomer, Airflow en Fabric, AWS MWAA/GCP Composer, o **Airflow propio**. Elegimos propio en una VM barata para entender cada pieza (ADR-005).

## Piezas de Airflow 3 (lo que levanta `infra/airflow/docker-compose.yaml`)
| Servicio | Qué hace |
|---|---|
| `postgres` | base de metadatos: DAGs, corridas, estados, conexiones |
| `api-server` | la interfaz web y la API (puerto 8080) |
| `scheduler` | decide qué tarea toca correr |
| `dag-processor` | lee y parsea los archivos `.py` de DAGs |
| `triggerer` | espera tareas *deferrable* (las de Databricks) sin ocupar workers |
| `init` | `airflow db migrate` una vez |

## Paso 1 · Verificar que levantó
cloud-init clonó el repo y ejecutó `docker compose up -d` al crear la VM.
```bash
az vm run-command invoke -g $RG -n vm-airflow --command-id RunShellScript \
  --scripts "cd /opt/andes/infra/airflow && docker compose ps"
```
Abrí `AIRFLOW_URL` (de `.env.azure`) → usuario `admin` / la clave que Airflow 3 genera: 
```bash
az vm run-command invoke -g $RG -n vm-airflow --command-id RunShellScript \
  --scripts "cd /opt/andes/infra/airflow && docker compose exec -T api-server cat /opt/airflow/simple_auth_manager_passwords.json.generated"
```
💥 La página no carga → la regla del NSG permite solo TU IP; si cambió, actualizala (bloque 9 de deploy.sh). ⚠️ Nunca abras 8080 a `0.0.0.0/0`: Airflow guarda credenciales de todo.

## Paso 2 · Conexión a Databricks y variables
Admin → **Connections → +** → tipo *Databricks* → id `databricks_default` → Host = `DATABRICKS_HOST` → Password = token del service principal.
Admin → **Variables**: `andes_catalog=andes_prod`, `dbt_target=prod`, `databricks_http_path=<http path>`.

## Paso 3 · Activar los DAGs
Encendé `andes_pos_15min` y `andes_daily`. Disparo manual de `andes_daily` para probar.
![Intento 1 rojo, intento 2 verde](../img/f5_15_inc04_airflow_recuperado.png)
*`andes_pos_15min` durante el simulacro INC-04: intento 1 ✗, intento 2 ✓.*
![andes_daily 5/5 en verde](../img/f3_26_airflow_andes_daily_verde.png)
*`andes_daily` en verde, después de 7 corridas y 7 problemas (P-22 a P-28). Mirá el GIF `docs/gifs/airflow_7_corridas_hasta_verde.gif`.*

💥 **Errores comunes**
| Mensaje | Causa | Solución |
|---|---|---|
| DAG no aparece | error de import | banner rojo arriba de la lista; `python scripts/check_dags.py` |
| `Job andes_daily_batch not found` | el bundle de prod no se desplegó o el nombre tiene prefijo `[dev ...]` | desplegar `-t prod` (CI/CD) |
| Sensor eternamente en *up_for_reschedule* | no hay archivo de stock para `{{ ds }}` | correr `python -m andes_gen files --date <ds>` |
| `401 Unauthorized` de Databricks | token vencido | rotar el secreto del service principal |
| Contenedores reiniciándose (VM lenta) | memoria insuficiente | B2ms (8 GB) es el mínimo; revisar `docker stats` |
