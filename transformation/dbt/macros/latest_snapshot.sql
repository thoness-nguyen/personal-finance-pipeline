{# Rows from the most recent daily snapshot of a raw sheet table. #}
{% macro latest_snapshot(source_name, table_name) -%}
(
  select * from {{ source(source_name, table_name) }}
  where snapshot_date = (select max(snapshot_date) from {{ source(source_name, table_name) }})
)
{%- endmacro %}
