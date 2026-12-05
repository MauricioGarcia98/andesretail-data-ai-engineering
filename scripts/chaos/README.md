# Caos controlado (incidentes del laboratorio)

| Incidente | Comando | Runbook |
|---|---|---|
| INC-01 schema drift | `python -m andes_gen files --drift` | docs/runbooks/INC-01_schema_drift_proveedor.md |
| INC-02 duplicados | `python -m andes_gen pos --minutes 2 --chaos duplicates` | INC-02 |
| INC-03 datos tardíos | `python -m andes_gen pos --minutes 2 --chaos late` | INC-03 |
| INC-04 credencial rotada | `bash scripts/chaos/inc04_rotate_eventhubs_key.sh` | INC-04 |
| INC-05 cantidades negativas | `python -m andes_gen pos --minutes 2 --chaos negative` | INC-05 |
| INC-06 Azure SQL pausada | `bash scripts/chaos/inc06_pause_sql.sh` | INC-06 |

Regla de oro: **nunca** provocar un incidente sin tener abierto el runbook y sin saber cómo volver atrás.
