-- Producto + último precio vigente informado por el proveedor.
with precios as (
    select sku, precio_lista, costo, vigencia_desde,
           row_number() over (partition by sku order by vigencia_desde desc) as rn
    from {{ silver('supplier_prices') }}
)
select p.sku, p.descripcion, p.categoria, p.marca, p.proveedor_id,
       coalesce(pr.precio_lista, p.precio_lista) as precio_lista_vigente,
       coalesce(pr.costo, p.costo)               as costo_vigente,
       pr.vigencia_desde
from {{ silver('products') }} p
left join precios pr on pr.sku = p.sku and pr.rn = 1
