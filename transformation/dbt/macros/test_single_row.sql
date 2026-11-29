{# Generic test: the model has exactly one row. #}
{% test single_row(model) %}
select n from (select count(*) as n from {{ model }}) where n != 1
{% endtest %}
