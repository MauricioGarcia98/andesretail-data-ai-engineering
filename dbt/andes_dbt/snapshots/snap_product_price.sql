{% snapshot snap_product_price %}
{# SCD tipo 2: guarda la HISTORIA de precios. Pregunta de negocio: "¿cuánto margen ganábamos con
   este producto antes del aumento del proveedor?". Sin snapshot, el precio viejo se pierde. #}
{{ config(unique_key='sku', strategy='check', check_cols=['precio_lista_vigente', 'costo_vigente']) }}
select sku, precio_lista_vigente, costo_vigente from {{ ref('stg_products') }}
{% endsnapshot %}
