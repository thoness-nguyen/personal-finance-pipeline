-- Days whose day-to-day spending was far outside the model's expectation (last 400 days).
-- depends_on: {{ ref('ml_daily_spend_forecast') }}
select
    date(date_day) as date_day,
    spend,
    lower_bound,
    upper_bound,
    anomaly_probability
from ml.detect_anomalies(model {{ ml_model('arima_daily_discretionary') }},
                         struct(0.99 as anomaly_prob_threshold))
where is_anomaly
  and date(date_day) >= date_sub(current_date('{{ var("time_zone") }}'), interval 400 day)
