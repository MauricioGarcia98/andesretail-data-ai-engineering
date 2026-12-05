# 01 · La empresa: AndesRetail

> Empresa ficticia, problemas reales. Todo el laboratorio sale de acá: si una herramienta no resuelve uno de estos problemas, no está en el proyecto.

## Quiénes son
Cadena argentina de **40 supermercados** (hiper, super y express) en 9 provincias + **tienda online** con envío a domicilio. ~150 SKUs propios en el simulador (en la vida real serían miles), 7 proveedores principales, programa de fidelidad **Andes Club** (20.000 socios).

## Sistemas que ya existen (fuentes)
| Sistema | Qué genera | Cómo entrega los datos | En el laboratorio |
|---|---|---|---|
| POS de cajas (40 tiendas, ~12 cajas c/u) | una línea por producto vendido | **eventos en tiempo real** | Generador → Azure Event Hubs (protocolo Kafka) |
| E-commerce | clientes, pedidos, ítems, reseñas | **base transaccional** | Generador → Azure SQL Database |
| Proveedores | lista de precios diaria | **archivo CSV** por proveedor | Generador → ADLS Gen2 `landing/proveedores/` |
| WMS (depósito) | foto de stock por tienda | **archivo JSON** nocturno | Generador → ADLS Gen2 `landing/wms/` |

## Equipo de datos (organigrama)
- **Head of Data:** Carolina Paz
- **Data Engineering (vos):** pipelines, calidad, operación, guardia (on-call)
- **AI Engineering:** agente de operaciones, IA en pipelines
- **Data Analytics:** dashboards y análisis para Comercial y Finanzas (ver el otro proyecto)

## Stakeholders (los que abren tickets)
| Persona | Cargo | Qué necesita |
|---|---|---|
| Lucía Ferreyra | Gerente Comercial | venta diaria por tienda/categoría a las 08:00 |
| Martín Sosa | Gerente de Operaciones | alertas de quiebre de stock |
| Ana Gutiérrez | Controller (Finanzas) | que la venta del dashboard **cuadre** con el cierre de caja |
| Diego Ríos | Atención al Cliente | motivos de quejas en reseñas |

## Problemas de negocio (y cómo los ataca el laboratorio)
| # | Problema | Métrica | Solución en el proyecto |
|---|---|---|---|
| P1 | Quiebres de stock: se pierden ventas porque la góndola está vacía y nadie se entera | venta diaria en riesgo | `gold.stock_alerts` (stock WMS + velocidad de venta) |
| P2 | La venta del dashboard no cuadra con Finanzas | diferencia % vs cierre | dedup idempotente + test de conciliación + definición única de venta neta |
| P3 | Los reportes llegan tarde (hoy un Excel a las 11:00) | hora de disponibilidad | pipeline nocturno con SLA 07:30 + streaming cada 15 min |
| P4 | Cambios de precios de proveedores rompen márgenes | margen por categoría | ingesta tolerante a cambios (rescue) + historia de precios (SCD2) |
| P5 | Nadie sabe qué proceso falló ni por qué (se enteran por el usuario) | tiempo de detección | `ops.pipeline_runs` + alertas + **agente de IA de operaciones** |
| P6 | Atención al Cliente lee reseñas a mano | reseñas clasificadas/día | `gold.review_sentiment` con AI Functions |
