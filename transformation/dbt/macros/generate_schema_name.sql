{# Use the configured schema as-is (staging/core/marts) instead of dbt's default
   "<target>_<custom>" naming, so datasets match the ones Terraform created. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name is not none else target.schema }}
{%- endmacro %}
