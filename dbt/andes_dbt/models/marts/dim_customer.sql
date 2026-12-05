select customer_id, nombre, provincia, fecha_alta, segmento from {{ ref('stg_customers') }}
