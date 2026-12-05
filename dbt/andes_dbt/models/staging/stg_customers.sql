select customer_id, nombre, provincia, cast(fecha_alta as date) as fecha_alta, segmento
from {{ silver('customers') }}
