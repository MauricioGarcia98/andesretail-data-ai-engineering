-- Líneas de pedidos online. Regla de negocio acordada con Finanzas: un pedido cuenta como venta
-- cuando está pagado (paid/shipped/delivered). Los cancelados NO son venta.
select
    concat(o.order_id, '-', cast(i.line_no as string)) as sale_line_id,
    'online'                                            as channel,
    'ONLINE'                                            as store_id,
    o.order_id                                          as document_id,
    i.sku,
    o.customer_id,
    cast(o.created_at as timestamp)                     as sold_at,
    cast(o.created_at as date)                          as sale_date,
    'sale'                                              as event_type,
    i.qty,
    cast(i.unit_price as double)                        as unit_price,
    0.0                                                 as discount_pct,
    round(i.qty * cast(i.unit_price as double), 2)      as net_amount,
    'online'                                            as payment_method
from {{ silver('orders') }} o
join {{ silver('order_items') }} i on i.order_id = o.order_id
where o.status in ('paid', 'shipped', 'delivered')
