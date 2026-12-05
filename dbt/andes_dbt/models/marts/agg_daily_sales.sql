-- Tabla chica y pre-agregada para el dashboard: el dashboard no debe escanear millones de líneas en
-- cada clic. "Venta neta" = ventas - devoluciones (definición única acordada con Finanzas).
select
    sale_date, store_id, channel, categoria,
    count(distinct document_id)                                  as tickets,
    sum(case when is_return = 0 then net_amount else 0 end)      as venta_bruta,
    sum(case when is_return = 1 then net_amount else 0 end)      as devoluciones,
    sum(net_amount)                                              as venta_neta,
    sum(margin_amount)                                           as margen
from {{ ref('fct_sales') }}
group by 1, 2, 3, 4
