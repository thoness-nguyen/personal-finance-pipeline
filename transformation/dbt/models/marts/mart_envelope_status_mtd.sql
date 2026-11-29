-- This month so far, per envelope: used %, projected month-end and safe spend per day.
-- Day-to-day categories are projected linearly; lumpy ones (rent, family, fees)
-- are projected as the larger of what is spent and what is budgeted.
{% set daily_categories = ['Food & Drinks', 'Transportation', 'Entertainment', 'Dating',
                           'Personal Care', 'Shopping', 'Miscellaneous'] %}
with today as (
    select
        current_date('{{ var("time_zone") }}') as today,
        date_trunc(current_date('{{ var("time_zone") }}'), month) as month_start,
        extract(day from current_date('{{ var("time_zone") }}')) as days_elapsed,
        extract(day from last_day(current_date('{{ var("time_zone") }}'))) as days_in_month
),

rows_this_month as (
    select b.*
    from {{ ref('mart_budget_vs_actual_monthly') }} as b
    join today on b.month_start = today.month_start
),

projected as (
    select
        r.*,
        today.today,
        today.days_elapsed,
        today.days_in_month,
        today.days_in_month - today.days_elapsed + 1 as days_left_incl_today,
        r.category in ('{{ daily_categories | join("', '") }}') as is_daily_category,
        case
            when r.category in ('{{ daily_categories | join("', '") }}')
                then cast(round(r.actual / today.days_elapsed * today.days_in_month) as int64)
            else greatest(r.actual, r.budgeted)
        end as projected_eom
    from rows_this_month as r
    cross join today
)

select
    today,
    month_start,
    category,
    budgeted,
    actual as spent_mtd,
    remaining,
    pct_used,
    projected_eom,
    if(budgeted > 0, cast(round(greatest(budgeted - actual, 0) / days_left_incl_today) as int64), null)
        as safe_to_spend_per_day,
    days_elapsed,
    days_in_month,
    is_daily_category,
    case
        when budgeted = 0 then 'no_budget'
        when actual > budgeted then 'over'
        when pct_used >= 0.8 then 'warn'
        when projected_eom > budgeted * 1.05 then 'projected_over'
        else 'ok'
    end as status
from projected
