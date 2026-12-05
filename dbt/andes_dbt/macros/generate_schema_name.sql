{# Por defecto dbt arma "<schema_del_perfil>_<schema_custom>" (ej. dbt_gold). Queremos "gold" exacto,
   porque el catálogo (andes_dev / andes_prod) ya separa los entornos. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
  {{ custom_schema_name if custom_schema_name else target.schema }}
{%- endmacro %}
