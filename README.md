<div align="center">

# 🛒 AndesRetail · Plataforma de datos E2E en Azure

**Ventas en tiempo real → lakehouse → dashboard con IA. Con incidentes de producción reales y cómo los resolví.**

![Azure](https://img.shields.io/badge/Azure-0078D4?logo=microsoftazure&logoColor=white)
![Databricks](https://img.shields.io/badge/Databricks-FF3621?logo=databricks&logoColor=white)
![Kafka](https://img.shields.io/badge/Kafka%20(Event%20Hubs)-231F20?logo=apachekafka&logoColor=white)
![Airflow](https://img.shields.io/badge/Airflow%203-017CEE?logo=apacheairflow&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Costo](https://img.shields.io/badge/costo%20real-%3C%2010%20USD-2ea44f)

</div>

![Arquitectura con íconos oficiales](docs/diagramas/arquitectura_azure.png)

## En 30 segundos

AndesRetail es una cadena **simulada** de 40 supermercados con e-commerce. Armé su plataforma de datos de punta a punta en Azure **real**, la operé en producción y le **rompí cosas a propósito** para demostrar que la sé mantener.

| | |
|---|---|
| **Fuentes** | 4: ventas POS en vivo (Kafka), e-commerce (Azure SQL), listas de precios de 7 proveedores (CSV) y stock del WMS (JSON) |
| **Lakehouse** | bronze → silver → gold en Databricks + Unity Catalog, con entornos dev y prod desplegados por bundle |
| **Calidad** | 28 tests de dbt, 12 tests unitarios, cuarentena de datos malos y `source freshness` antes de construir gold |
| **Orquestación** | Airflow 3: 3 DAGs con tareas *deferrable*, sensores y alertas |
| **IA** | un agente de operaciones que diagnostica fallas leyendo logs y runbooks, más Genie para preguntar en español |
| **Producción** | 2 incidentes provocados y resueltos en vivo, **30 problemas reales** documentados y una recuperación de INC-04 en ~15 min sin perder datos |
| **Costo** | tope de **10 USD** con borrado automático, y todo borrado al terminar |

## La historia en GIFs (capturas reales, datos personales tapados)

<table>
<tr>
<td width="50%"><b>7 corridas hasta el verde</b>: Airflow 3 en una VM, 6 fallas distintas y sus arreglos<br><img src="docs/gifs/airflow_7_corridas_hasta_verde.gif"></td>
<td width="50%"><b>INC-04</b>: rotan la clave de Kafka → rojo → la IA lo diagnostica → recupera sin perder ventas<br><img src="docs/gifs/inc04_credencial_rotada.gif"></td>
</tr>
<tr>
<td><b>INC-01</b>: el proveedor cambia una columna → cuarentena → test → fix → deploy a prod<br><img src="docs/gifs/inc01_proveedor_cambia_columna.gif"></td>
<td><b>Dashboard + Genie</b>: dónde se gana plata, qué reponer primero y preguntas en español<br><img src="docs/gifs/dashboard_y_genie.gif"></td>
</tr>
</table>

Recorrido por el portal de Azure y Databricks: [`docs/gifs/tour_azure_y_databricks.gif`](docs/gifs/tour_azure_y_databricks.gif) · Borrado final: [`docs/gifs/teardown_borrar_todo.gif`](docs/gifs/teardown_borrar_todo.gif)

## El problema de negocio

| Dolor de AndesRetail | Qué construí | Dónde verlo |
|---|---|---|
| Quiebres de stock que nadie ve hasta que el cliente se queja | `stock_alerts`: productos bajo el mínimo que se venden, ordenados por **plata en riesgo por día** | Dashboard: 82 alertas, ARS 189 mil/día |
| "Las ventas no me dan igual que a Finanzas" | Una sola definición de *venta neta*, testeada en dbt | `agg_daily_sales` + tests |
| Márgenes rotos cuando un proveedor cambia el archivo | Auto Loader en modo *rescue* + cuarentena: no se pierde nada y gold no se ensucia | Simulacro INC-01 |
| Fallas que descubre el usuario antes que el equipo | Alertas de Airflow + `freshness` + agente de IA que lee los logs | Simulacro INC-04 |
| Reportes con datos viejos sin que nadie se entere | `dbt source freshness` frena el build si silver tiene más de 2 h | P-27, P-28 |

## Cómo fluye el dato

![Medallion](docs/diagramas/d1_medallion.png)

<details>
<summary><b>¿Quién dispara a quién? (Airflow → Databricks → dbt)</b></summary>

![Orquestación](docs/diagramas/d4_orquestacion.png)
</details>

## Decisiones (y por qué NO las alternativas)

| Decisión | Por qué | Por qué no la alternativa |
|---|---|---|
| Event Hubs con protocolo Kafka | Kafka administrado y barato: el código es Kafka estándar | Kafka propio en VMs: operarlo cuesta más que el dato |
| Micro-batch cada 15 min (`availableNow`) | El negocio pide frescura de 15 min. El cluster se apaga entre corridas | Streaming 24/7: ~100 veces más caro para el mismo valor |
| Airflow en una VM chica | Las dependencias cruzan sistemas (archivo del WMS → Databricks → dbt) | Workflows de Databricks solo ve Databricks. ADF es más caro y menos portable |
| dbt para gold | SQL testeado, documentado y con linaje | Más notebooks: sin tests ni contrato |
| Secretos en Key Vault (secret scope) | Rotar una credencial no exige redeploy: se probó en INC-04 | Variables en el código o en el job |
| Cuarentena en vez de fallar o descartar | No se pierde nada y el reporte sigue con el último dato bueno | Descartar en silencio o frenar todo el pipeline |

Detalle completo: [ADRs](docs/decisiones/ADRs.md) · [DECISIONES](docs/bitacora/DECISIONES.md)

## 30 problemas reales (no los escondo, son la parte más valiosa)

![Mapa de problemas](docs/diagramas/d3_problemas.png)

Cada uno está en [`PROBLEMAS.md`](docs/bitacora/PROBLEMAS.md) con el mensaje exacto, la hipótesis, la causa, la solución y por qué así. Mis tres favoritos para una entrevista:

- **P-28, zonas horarias mezcladas:** los pedidos de hoy "parecían" de hace 3 horas. La app de e-commerce guardaba la hora de Argentina y la tabla de clientes, UTC. Era además un bug latente de **ventas por día** (los pedidos entre las 21 y las 24 caían en el día siguiente).
- **P-26, dbt sale con código 2 sin ningún mensaje:** no era SQL, eran permisos. Lo encontré reproduciendo el error a mano con el mismo usuario (uid 50000).
- **P-29, un runbook que falló en el incidente:** el comando tenía una variable que no existía. Un runbook no está terminado hasta que alguien lo ejecuta.

## Simulacro INC-04 paso a paso

![INC-04](docs/diagramas/d2_inc04.png)

## Uso de IA (con honestidad)

- **En el producto:** un agente de operaciones (Llama 3.3 70B en Databricks Model Serving, *tool calling*) que responde *"¿qué falló y cómo lo arreglo?"* usando solo datos reales: corridas fallidas y runbooks. Genie permite preguntar en español sobre gold. AI Functions en SQL clasifican las reseñas.
- **Para construirlo:** trabajé con un asistente de IA. **Registré las 11 veces que se equivocó** y cómo lo detecté ([`USO_DE_IA.md`](docs/bitacora/USO_DE_IA.md)). Las decisiones, el presupuesto y la verificación de cada resultado en Azure fueron míos.

## Lo que aprendí

- **2 de cada 3 fallas fueron de entorno, no de lógica:** permisos, variables, secretos, cuotas y zonas horarias. Por eso cada script valida sus entradas al principio (`${VAR:?}`).
- **Desplegar no es lo mismo que tener datos:** prod estaba "desplegado" y vacío. `freshness` lo detectó (P-27).
- **Un control en rojo puede ser la respuesta correcta:** cuando el simulador estaba apagado, freshness falló, y estaba bien que fallara.
- **El error real suele estar 3 niveles abajo:** Airflow y la UI de Databricks decían *"unexpected error"*, y la causa era `SaslAuthenticationException`.
- **Si un gráfico no cuenta una historia honesta, no va**, aunque los datos sean reales (IA-11).

## Correrlo

| Modo | Cómo | Costo |
|---|---|---|
| **Local** (10 min) | `pip install -r requirements-dev.txt && pytest -q && python scripts/local_pipeline.py` y después `cd dbt/andes_dbt && DBT_PROFILES_DIR=. dbt build --target local` | 0 |
| **Azure completo** | [Tutorial paso a paso](docs/tutorial/00_indice_y_conceptos.md): 12 capítulos para principiantes, cada paso por portal (clics) y por código | < 10 USD, con borrado automático |
| **Borrar todo** | `bash infra/azure/teardown.sh` | — |

Cada acción en la nube está en [`REGISTRO_ACCIONES.md`](docs/bitacora/REGISTRO_ACCIONES.md) con Camino A (portal), Camino B (código), cómo verificar, cómo deshacer y costo.

## Estructura

```
generator/          simulador de las 4 fuentes, con modo caos (duplicados, tardíos, drift)
databricks/         bundle (dev/prod): jobs bronze/silver + lib testeada + migraciones
dbt/andes_dbt/      gold: hechos, dimensiones, SCD2, alertas de stock, IA en SQL, 28 tests
airflow/dags/       andes_pos_15min · andes_daily · andes_local_demo
ai/ops_agent/       agente de operaciones (tool calling) + casos de evaluación
dashboards/         dashboard AI/BI como código (generador + deploy que prueba los datos)
infra/              Azure (deploy, tope de costo, teardown) · Databricks · Airflow en VM
docs/               tutorial · runbooks · ADRs · bitácora · diagramas · GIFs · 74 capturas reales
```

---

**Mauricio Nahuel García** · Data Engineer · [LinkedIn](https://www.linkedin.com/in/nahuel-garcía-data)
*Proyecto 1 de 10 de la serie AndesRetail Labs.*
