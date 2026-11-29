{# BigQuery ML models, (re)trained nightly in a pre-hook of the model that reads them.
   Model objects live in dataset `ml`; the forecast tables are normal dbt tables in `marts`. #}

{% macro ml_model(name) -%}
`{{ target.project }}`.ml.{{ name }}
{%- endmacro %}

{% macro train_monthly_spend_model() %}
create or replace model {{ ml_model('arima_monthly_spend') }}
options (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'month_start',
  time_series_data_col = 'spend',
  data_frequency = 'MONTHLY',
  auto_arima = true
) as
select month_start, spend
from {{ ref('mart_monthly_summary') }}
where month_start < date_trunc(current_date('{{ var("time_zone") }}'), month)  -- complete months only
{% endmacro %}

{% macro daily_categories_sql() -%}
('{{ var("daily_categories") | join("', '") }}')
{%- endmacro %}

{% macro train_daily_spend_model() %}
create or replace model {{ ml_model('arima_daily_discretionary') }}
options (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'date_day',
  time_series_data_col = 'spend',
  data_frequency = 'DAILY',
  holiday_region = 'VN',
  auto_arima = true
) as
select d.date_day, coalesce(s.spend, 0) as spend
from {{ ref('dim_date') }} as d
left join (
  select txn_date, sum(spend_amount) as spend
  from {{ ref('fct_transactions') }}
  where category in {{ daily_categories_sql() }}
  group by txn_date
) as s on s.txn_date = d.date_day
where d.date_day < current_date('{{ var("time_zone") }}')  -- complete days only
{% endmacro %}
