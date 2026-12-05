select cast(fecha as date) as fecha, store_id, sku, stock_unidades, stock_minimo from {{ silver('stock_daily') }}
