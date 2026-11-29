-- Total spending forecast: this month and the next 3, with an 80% range.
-- Trained on complete months only (ARIMA_PLUS, BigQuery ML).
{{ config(pre_hook="{{ train_monthly_spend_model() }}") }}
-- depends_on: {{ ref('mart_monthly_summary') }}
select
    date(forecast_timestamp) as month_start,
    cast(round(forecast_value) as int64) as forecast_spend,
    cast(round(greatest(prediction_interval_lower_bound, 0)) as int64) as lower_spend,
    cast(round(prediction_interval_upper_bound) as int64) as upper_spend
from ml.forecast(model {{ ml_model('arima_monthly_spend') }}, struct(4 as horizon, 0.8 as confidence_level))
