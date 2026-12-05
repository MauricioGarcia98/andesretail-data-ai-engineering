-- INC-05: ninguna VENTA puede tener cantidad <= 0 (las devoluciones sí son negativas).
-- Un test singular devuelve las filas que violan la regla: 0 filas = test OK.
select * from {{ ref('fct_sales') }} where event_type = 'sale' and qty <= 0
