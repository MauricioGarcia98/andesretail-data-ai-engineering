# 02 · El generador de datos (`andes_gen`)

## Para qué existe
No tenemos cajas de supermercado reales. El generador **simula los sistemas de la empresa** y escribe en las mismas fuentes que existirían en la realidad (Kafka, base SQL, archivos). El pipeline nunca sabe que los datos son sintéticos: eso es lo que hace al laboratorio realista.

## Qué hay adentro (leé el código: está comentado línea por línea)
| Archivo | Qué hace | Detalle de realismo |
|---|---|---|
| `catalog.py` | tiendas, productos, proveedores, clientes | semilla fija (42): siempre los mismos maestros |
| `events.py` | tickets POS, pedidos, listas de precios, stock | curva horaria, fin de semana +35%, 40% sin cliente, 2% devoluciones |
| `sinks.py` | escribe en Kafka/Event Hubs, SQL, archivos | misma clase sirve local y Azure (config por variables de entorno) |
| `__main__.py` | la línea de comandos | subcomandos `seed`, `pos`, `ecommerce`, `files`, `run` |

## Paso 1 · Probarlo sin ninguna infraestructura (modo archivo)
```bash
cd generator
export KAFKA_BOOTSTRAP=file:///tmp/andes/pos LOCAL_LANDING=/tmp/andes/landing
python -m andes_gen files --date 2026-12-03
python -m andes_gen pos --minutes 0.1 --tps 3
head -c 500 $(ls /tmp/andes/pos/* | head -1)
```
Salida real (de la ejecución de este laboratorio):
```
INFO archivo escrito: proveedores/precios/2026-12-03/PRV01_2026-12-03.csv
...
INFO POS: 118 eventos enviados (errores de entrega: 0)
{"event_id": "8f51483d-...", "event_type": "sale", "store_id": "T003", "pos_id": "T003-POS02",
 "ticket_id": "T003-20261204205458-2531", "line_no": 1, "sku": "SKU00051", "qty": 4,
 "unit_price": 4800.0, "discount_pct": 0.0, "payment_method": "debito", "customer_id": null, ...}
```
**Por qué `KAFKA_BOOTSTRAP=file://`:** te deja ver exactamente qué viajaría por Kafka sin levantar nada. Los tests de CI usan este modo.

## Paso 2 · Con fuentes reales locales (Docker en Codespaces)
```bash
docker compose -f docker-compose.local.yml up -d     # Redpanda + Console + SQL Server
export KAFKA_BOOTSTRAP=localhost:19092
export SQL_URL='mssql+pymssql://sa:Andes_Local_2026!@localhost:1433/master'
python -m andes_gen seed          # crea tablas y carga 20.000 clientes
python -m andes_gen pos --minutes 2
python -m andes_gen ecommerce --orders 200
```
Abrí la pestaña **Ports** de Codespaces → puerto **8080** → Redpanda Console → *Topics → pos-sales*: vas a ver mensajes, particiones y offsets.

**¿Por qué Redpanda localmente y Event Hubs en Azure?** Los dos hablan protocolo Kafka. Probás gratis en local y en la nube cambiás **solo** variables de entorno.

💥 **Error común:** `Login failed for user 'sa'` → SQL Server tarda ~30 s en arrancar; esperá y reintentá. `docker logs <id_sqlserver>` muestra cuándo está listo.
💥 **Error común:** `Local: Broker transport failure` → Redpanda no está arriba o `KAFKA_BOOTSTRAP` apunta mal (`localhost:19092`, no `9092`: el 9092 es la dirección *interna* de la red de Docker).

## Paso 3 · Entender el modo caos
`--chaos duplicates | late | negative` y `files --drift` rompen los datos **igual que se rompen en producción**. Los usás en el capítulo 10. Mirá `apply_chaos()` en `events.py`: cada modo está explicado.

> 🎤 **Entrevista:** "¿Cómo generaste los datos?" → Generador propio en Python con reglas de negocio (estacionalidad, devoluciones, clientes recurrentes) que escribe en las fuentes reales (Event Hubs, Azure SQL, ADLS), con modo caos para provocar incidentes reproducibles.
