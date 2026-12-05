# INC-06 · La carga de e-commerce falla: Azure SQL pausada o sin cuota gratis

| Campo | Valor |
|---|---|
| Severidad | SEV-3 (se recupera solo) / SEV-2 (cuota agotada) |
| Cómo provocarlo | Esperar 1 h sin uso (auto-pausa) o `bash scripts/chaos/inc06_pause_sql.sh` |
| Detecta | `bronze_ecommerce` en rojo en el primer intento y verde en el reintento |

## 1. Síntoma
```
com.microsoft.sqlserver.jdbc.SQLServerException: Database 'andes_ecommerce' on server
'sql-andesretail-dev' is not currently available. Please retry the connection later.
```
o, con la cuota agotada: `The database has reached its free amount limit for this month.`

## 2. Diagnóstico
1. Portal → SQL database → **Overview**: estado *Paused*/*Online*.
2. **Free amount remaining** (vCore-seconds): si es 0 → la base queda pausada hasta el mes que viene.
3. Métrica `app_cpu_billed`: ¿qué consume? (consultas sin índice, el generador corriendo de más).

## 3. Causa raíz
Oferta gratis = serverless con auto-pausa. La primera conexión "despierta" la base (~1 min). Si el loginTimeout es corto, falla.

## 4. Solución
- Ya implementado: `loginTimeout=90` en el JDBC + `max_retries: 3` con 90 s entre intentos en el job.
- Cuota agotada: bajar la frecuencia del generador (`run` cada 15 min en vez de 5) y revisar el índice `ix_orders_updated_at` (sin índice, cada carga incremental hace full scan).

## 5. 🎤 En la entrevista
Diferencia entre **reintentar** (errores transitorios: pausa, red) y **fallar rápido** (errores permanentes: credencial inválida, tabla inexistente). Reintentar un error permanente solo demora la alerta.
