-- Each category's envelope vs what was actually spent (or saved / repaid), per month.
with actual as (
    select month_start, category, sum(plan_amount) as actual
    from {{ ref('fct_transactions') }}
    where not is_mirror_leg and plan_amount != 0 and category is not null
    group by month_start, category
),

budget as (
    select month_start, category, budgeted, is_carried_forward
    from {{ ref('int_plan_items_filled') }}
)

select
    coalesce(budget.month_start, actual.month_start) as month_start,
    coalesce(budget.category, actual.category) as category,
    coalesce(budget.budgeted, 0) as budgeted,
    coalesce(actual.actual, 0) as actual,
    coalesce(budget.budgeted, 0) - coalesce(actual.actual, 0) as remaining,
    safe_divide(coalesce(actual.actual, 0), nullif(budget.budgeted, 0)) as pct_used,
    budget.budgeted is not null as has_budget,
    coalesce(budget.is_carried_forward, false) as is_carried_forward
from budget
full outer join actual
    on budget.month_start = actual.month_start and budget.category = actual.category
