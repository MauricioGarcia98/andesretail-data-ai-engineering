-- Una fila por línea de ticket de tienda física. Solo renombra y tipa: la lógica de negocio va en marts.
select
    event_id                               as sale_line_id,
    'tienda'                               as channel,
    store_id,
    ticket_id                              as document_id,
    sku,
    customer_id,
    cast(event_ts as timestamp)            as sold_at,
    cast(sale_date as date)                as sale_date,
    event_type,
    qty,
    unit_price,
    discount_pct,
    net_amount,
    payment_method
from {{ silver('pos_sales_lines') }}
