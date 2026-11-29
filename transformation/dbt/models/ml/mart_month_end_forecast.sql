-- Month-end projection using the daily model for day-to-day categories.
-- Lumpy categories (rent, family, fees) use max(spent, budgeted) as in mart_envelope_status_mtd.
with today as (
    select
        current_date('{{ var("time_zone") }}') as today,
        date_trunc(current_date('{{ var("time_zone") }}'), month) as month_start,
        last_day(current_date('{{ var("time_zone") }}')) as month_end
),

daily_actual as (
    select sum(t.spend_amount) as spent
    from {{ ref('fct_transactions') }} as t, today
    where t.month_start = today.month_start and t.category in {{ daily_categories_sql() }}
),

daily_rest as (
    -- forecast days after today (today's entries are already in daily_actual)
    select sum(f.forecast_spend) as fc, sum(f.lower_spend) as lo, sum(f.upper_spend) as hi
    from {{ ref('ml_daily_spend_forecast') }} as f, today
    where f.date_day > today.today and f.date_day <= today.month_end
),

lumpy as (
    select sum(projected_eom) as projected
    from {{ ref('mart_envelope_status_mtd') }}
    where not is_daily_category and category not in ('Savings & Investing', 'Debt', 'Income')
)

select
    today.month_start,
    today.today,
    coalesce(daily_actual.spent, 0) as daily_spent_mtd,
    cast(round(coalesce(daily_rest.fc, 0)) as int64) as daily_forecast_remaining,
    coalesce(lumpy.projected, 0) as lumpy_projected,
    cast(round(coalesce(lumpy.projected, 0) + coalesce(daily_actual.spent, 0) + coalesce(daily_rest.fc, 0)) as int64)
        as projected_spend_model,
    cast(round(coalesce(lumpy.projected, 0) + coalesce(daily_actual.spent, 0) + coalesce(daily_rest.lo, 0)) as int64)
        as projected_low,
    cast(round(coalesce(lumpy.projected, 0) + coalesce(daily_actual.spent, 0) + coalesce(daily_rest.hi, 0)) as int64)
        as projected_high,
    (select projected_spend from {{ ref('rpt_kpi_month') }}) as projected_spend_linear
from today
cross join daily_actual
cross join daily_rest
cross join lumpy
