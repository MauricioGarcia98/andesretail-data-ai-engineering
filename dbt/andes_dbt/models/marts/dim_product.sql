select sku, descripcion, categoria, marca, proveedor_id, precio_lista_vigente, costo_vigente,
       round(1 - costo_vigente / nullif(precio_lista_vigente, 0), 4) as margen_lista
from {{ ref('stg_products') }}
