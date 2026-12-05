-- IA dentro del pipeline: clasifica el comentario de cada reseña con las AI Functions de Databricks
-- (un LLM administrado, sin servidores). Uso real: Atención al Cliente quiere ver los motivos de queja.
-- Costo: se procesan solo reseñas nuevas (incremental), no toda la historia en cada corrida.
{{ config(materialized='incremental', unique_key='review_id') }}
select
    review_id, order_id, rating, comentario, created_at,
    ai_analyze_sentiment(comentario)                                                  as sentimiento,
    ai_classify(comentario, array('envio', 'producto', 'cobro', 'atencion', 'otro'))  as motivo
from {{ ref('stg_reviews') }}
{% if is_incremental() %} where review_id > (select max(review_id) from {{ this }}) {% endif %}
