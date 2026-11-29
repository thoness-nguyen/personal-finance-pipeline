-- Spending per category per month, with the 3-month average before it and last year.
with months as (
    select distinct month_start from {{ ref('dim_date') }}
    where month_start <= date_trunc(current_date('{{ var("time_zone") }}'), month)
),

cats as (
    select distinct category from {{ ref('fct_transactions') }} where spend_amount != 0 and category is not null
),

spend as (
    select month_start, category, sum(spend_amount) as spend
    from {{ ref('fct_transactions') }}
    where spend_amount != 0
    group by month_start, category
),

grid as (
    select months.month_start, cats.category, coalesce(spend.spend, 0) as spend
    from months
    cross join cats
    left join spend on spend.month_start = months.month_start and spend.category = cats.category
)

select
    month_start,
    category,
    spend,
    avg(spend) over (partition by category order by month_start rows between 3 preceding and 1 preceding)
        as avg_prev_3_months,
    lag(spend, 12) over (partition by category order by month_start) as spend_same_month_last_year
from grid
