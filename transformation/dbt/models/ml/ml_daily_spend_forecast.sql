-- Day-to-day spending forecast (daily categories only) for the next ~10 weeks.
-- Knows weekly patterns and Vietnamese holidays (holiday_region = VN).
{{ config(pre_hook="{{ train_daily_spend_model() }}") }}
-- depends_on: {{ ref('fct_transactions') }}
-- depends_on: {{ ref('dim_date') }}
select
    date(forecast_timestamp) as date_day,
    greatest(forecast_value, 0) as forecast_spend,
    greatest(prediction_interval_lower_bound, 0) as lower_spend,
    prediction_interval_upper_bound as upper_spend
from ml.forecast(model {{ ml_model('arima_daily_discretionary') }}, struct(70 as horizon, 0.8 as confidence_level))
