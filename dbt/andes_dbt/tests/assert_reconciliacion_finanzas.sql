-- Conciliación: la venta neta del agregado tiene que ser igual a la suma del hecho (tolerancia 1 peso).
-- Es el test que hubiera evitado el ticket "el dashboard no cuadra con Finanzas".
with a as (select sum(venta_neta) v from {{ ref('agg_daily_sales') }}),
     f as (select sum(net_amount) v from {{ ref('fct_sales') }})
select * from a, f where abs(a.v - f.v) > 1
