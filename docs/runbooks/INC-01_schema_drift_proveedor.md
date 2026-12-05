# INC-01 · Un proveedor cambió las columnas del archivo de precios (schema drift)

| Campo | Valor |
|---|---|
| Severidad | SEV-2 (dato de negocio incorrecto, no hay caída total) |
| Cómo provocarlo | `python -m andes_gen files --drift` (proveedor PRV03 renombra `precio_lista` → `precio_lista_ars` y agrega `moneda`) |
| Detecta | tarea `silver_batch` en rojo (`precios en cuarentena`) y/o test dbt `not_null_dim_product_precio_lista_vigente` |

## 1. Síntoma
- Ticket de Comercial: *"En el dashboard, las bebidas aparecen con 100% de margen desde hoy"*.
- Airflow: `andes_daily` → `batch_databricks` falla con `ValueError: INC-01? N precios en cuarentena`.

## 2. Impacto
Todas las bebidas (proveedor Bebidas Andinas SA). Margen y precio vigente incorrectos → decisiones de precios erróneas.

## 3. Diagnóstico (en este orden, y por qué)
1. **¿Llegó el archivo?** (descartar lo más simple primero)
   ```sql
   SELECT _source_file, count(*) FROM andes_prod.bronze.supplier_prices_raw
   WHERE ingest_ts >= current_date() GROUP BY 1;
   ```
2. **¿Qué tiene de distinto?** Auto Loader guardó lo desconocido en `_rescued_data`:
   ```sql
   SELECT _source_file, _rescued_data FROM andes_prod.bronze.supplier_prices_raw
   WHERE _rescued_data IS NOT NULL LIMIT 5;
   ```
   Resultado: `{"precio_lista_ars":"5448.29","moneda":"ARS"}` → la columna cambió de nombre.
3. **Cuarentena**: `SELECT dq_reason, count(*) FROM andes_prod.silver.supplier_prices_quarantine GROUP BY 1;` → `precio_nulo`.

## 4. Causa raíz
El proveedor actualizó su sistema y cambió el layout del CSV sin avisar. El código original hacía `select("precio_lista")`.

## 5. Solución
- **Inmediata (mitigar):** avisar a Comercial que el margen de bebidas de hoy no es confiable; el dashboard sigue mostrando el último precio bueno (silver no reemplazó con nulos porque fueron a cuarentena).
- **Definitiva:** agregar el alias en `PRICE_ALIASES` (`databricks/lib/andes_transforms/catalog_files.py`).

## 6. Reproducir en dev → test → prod
```bash
git checkout -b fix/inc01-alias-precio-prv03
python -m andes_gen files --drift                    # genera el archivo roto en local
pytest tests/test_transforms.py -k schema_drift      # el test reproduce el caso (falla sin el alias)
# editar PRICE_ALIASES, volver a correr el test → verde
git commit -am "fix(INC-01): alias precio_lista_ars para PRV03" && git push
# PR → CI (tests) → merge a main → deploy automático del bundle a prod
```
Reprocesar el día: re-ejecutar el job `andes_daily_batch` (es idempotente: `silver_batch` hace overwrite).

## 7. Prevención
- Contrato de datos con proveedores (layout acordado + aviso de cambios).
- Alerta automática cuando `_rescued_data` no es nulo.

## 8. Postmortem (sin culpables)
El sistema funcionó como fue diseñado: no se perdió ningún dato (rescue + cuarentena) y el error se detectó antes de que lo viera Dirección. Faltaba la alerta temprana sobre `_rescued_data`.
