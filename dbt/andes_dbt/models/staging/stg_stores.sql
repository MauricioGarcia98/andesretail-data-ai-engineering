select store_id, nombre, provincia, ciudad, formato from {{ silver('stores') }}
union all
select 'ONLINE', 'Andes Online', 'Nacional', 'Nacional', 'ecommerce'
