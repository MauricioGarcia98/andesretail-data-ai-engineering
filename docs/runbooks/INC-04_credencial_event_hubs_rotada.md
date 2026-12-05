# INC-04 · El streaming deja de leer: credencial de Event Hubs rotada

| Campo | Valor |
|---|---|
| Severidad | SEV-1 (no entran ventas) |
| Cómo provocarlo | `bash scripts/chaos/inc04_rotate_eventhubs_key.sh` (regenera la clave primaria de la política `databricks-listen`) |
| Detecta | `andes_pos_15min` en rojo; agente de IA: *"bronze_pos_stream falló con SaslAuthenticationException"* |

## 1. Síntoma
Log de la tarea `bronze_pos`:
```
kafkashaded.org.apache.kafka.common.errors.SaslAuthenticationException:
Invalid SAS token / Unauthorized access. 'Listen' claim(s) are required
```

## 2. Impacto
Las ventas siguen llegando a Event Hubs (se retienen 7 días: **no se pierden**), pero el dashboard deja de actualizarse.

## 3. Diagnóstico
1. ¿Es de credenciales o de red? `SaslAuthenticationException` = credencial. (`TimeoutException` sería red/firewall.)
2. Portal → Event Hubs → `evh-andesretail-*` → **Shared access policies** → `databricks-listen` → ¿cuándo se regeneró? (Activity log).
3. ¿El secreto en Key Vault coincide? Key Vault → Secrets → `eventhubs-listen-connection-string` → fecha de la versión actual.

## 4. Causa raíz
Alguien (o una política de seguridad) rotó la clave, pero no se actualizó el secreto en Key Vault.

## 5. Solución
```bash
CONN=$(az eventhubs namespace authorization-rule keys list -g rg-andesretail-lab \
  --namespace-name $EH_NS --authorization-rule-name databricks-listen --query primaryConnectionString -o tsv)
az keyvault secret set --vault-name $KEYVAULT --name eventhubs-listen-connection-string --value "$CONN"
```
Databricks lee el secreto en cada corrida (secret scope respaldado por Key Vault) → **no hay que redeployar**. Re-ejecutar el job: el checkpoint retoma desde el último offset, sin pérdida ni duplicados.

## 6. Prevención
- Rotación con **dos claves**: actualizar Key Vault con la SECUNDARIA, esperar una corrida OK, recién ahí regenerar la primaria.
- Mejor aún: identidad administrada / Entra ID en lugar de claves SAS (ADR-004).
- Alerta de frescura: si `bronze_pos_stream` no tiene éxito en 45 min → alerta.

## 7. 🎤 En la entrevista
*"¿Perdiste datos durante la caída?"* → No: el broker retiene 7 días y el checkpoint guarda el offset. Al reanudar, se procesa el atraso con `maxOffsetsPerTrigger` para no saturar.
