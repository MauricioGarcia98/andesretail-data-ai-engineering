{{ config(
    materialized='incremental',
    unique_key='sale_line_id',
    incremental_strategy='merge' if target.type == 'databricks' else 'delete+insert',
    on_schema_change='append_new_columns'
) }}
-- Hecho de ventas unificado (tienda + online). Grano: una línea de venta.
-- Incremental con LOOKBACK (INC-03): en cada corrida se recalculan los últimos N días, porque una
-- tienda sin internet puede mandar ventas de ayer recién hoy. Si solo procesáramos "lo nuevo desde la
-- última fecha", esas ventas tardías nunca entrarían al reporte. unique_key + merge evita duplicarlas.
with ventas as (
    select * from {{ ref('stg_pos_sales') }}
    union all
    select * from {{ ref('stg_ecommerce_sales') }}
)
select
    v.*,
    p.categoria,
    p.costo_vigente * v.qty                           as cost_amount,
    v.net_amount - p.costo_vigente * v.qty            as margin_amount,
    case when v.event_type = 'return' then 1 else 0 end as is_return
from ventas v
left join {{ ref('stg_products') }} p on p.sku = v.sku
{% if is_incremental() %}
where v.sale_date >= (select {{ dbt.dateadd('day', -var('lookback_days'), 'max(sale_date)') }} from {{ this }})
{% endif %}
