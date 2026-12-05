-- Problema de negocio #1 de AndesRetail: quiebres de stock. Alerta = stock bajo el mínimo en la última
-- foto del WMS y el producto se vende (promedio 7 días > 0). Ordenado por venta perdida estimada.
with ult as (select max(fecha) as fecha from {{ ref('stg_stock') }}),
velocidad as (
    select store_id, sku, sum(qty) / 7.0 as unidades_dia
    from {{ ref('fct_sales') }}
    where channel = 'tienda' and is_return = 0
      and sale_date > (select {{ dbt.dateadd('day', -7, 'max(sale_date)') }} from {{ ref('fct_sales') }})
    group by 1, 2
)
select s.fecha, s.store_id, s.sku, p.descripcion, s.stock_unidades, s.stock_minimo,
       round(v.unidades_dia, 2)                                         as unidades_dia,
       round(v.unidades_dia * p.precio_lista_vigente, 2)                as venta_diaria_en_riesgo
from {{ ref('stg_stock') }} s
join ult on s.fecha = ult.fecha
join velocidad v on v.store_id = s.store_id and v.sku = s.sku
join {{ ref('dim_product') }} p on p.sku = s.sku
where s.stock_unidades < s.stock_minimo and v.unidades_dia > 0
