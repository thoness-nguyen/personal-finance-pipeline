-- Envelope vs actual for every month and category (Budget vs Actual page, heatmap).
select
    b.month_start,
    format_date('%Y-%m', b.month_start) as month_label,
    b.category,
    b.budgeted,
    b.actual,
    b.remaining,
    b.pct_used,
    b.has_budget,
    b.is_carried_forward,
    case
        when not b.has_budget then 'no budget'
        when b.actual > b.budgeted then 'over'
        when b.pct_used >= 0.8 then 'near limit'
        else 'within'
    end as status,
    b.month_start = date_trunc(current_date('{{ var("time_zone") }}'), month) as is_current_month
from {{ ref('mart_budget_vs_actual_monthly') }} as b
