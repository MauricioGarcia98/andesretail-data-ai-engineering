{# Devuelve la tabla silver correcta según dónde corre:
   DuckDB → lee el Parquet generado por scripts/local_pipeline.py
   Databricks → <catálogo>.silver.<tabla>   #}
{% macro silver(name) -%}
  {%- if target.type == 'duckdb' -%}
    read_parquet('{{ var("local_silver_path") }}/{{ name }}/*.parquet')
  {%- else -%}
    {{ source('silver', name) }}
  {%- endif -%}
{%- endmacro %}
