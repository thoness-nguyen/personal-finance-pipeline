-- The budget that applies to each month: the latest month that has a plan, carried
-- forward as a whole until a newer plan is entered in Plan_Items.
with plan_months as (
    select distinct month_start from {{ ref('stg_plan_items') }}
),

months as (
    select m as month_start
    from unnest(generate_date_array(
        (select min(month_start) from plan_months),
        date_trunc(current_date('{{ var("time_zone") }}'), month),
        interval 1 month
    )) as m
),

pick as (
    select months.month_start, max(plan_months.month_start) as plan_month
    from months
    join plan_months on plan_months.month_start <= months.month_start
    group by months.month_start
)

select
    pick.month_start,
    items.category,
    items.budgeted,
    pick.plan_month,
    pick.plan_month < pick.month_start as is_carried_forward
from pick
join {{ ref('stg_plan_items') }} as items on items.month_start = pick.plan_month
