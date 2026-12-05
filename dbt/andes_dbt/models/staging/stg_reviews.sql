select review_id, order_id, rating, comentario, cast(created_at as timestamp) as created_at
from {{ silver('reviews') }}
