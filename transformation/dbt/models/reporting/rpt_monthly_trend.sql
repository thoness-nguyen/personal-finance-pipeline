-- Monthly history for the Trends page: totals, envelope budget and a 3-month average.
{% set non_spend = "('Savings & Investing', 'Debt', 'Income')" %}
with budget as (
    select month_start, sum(budgeted) as spend_budget
    from {{ ref('mart_budget_vs_actual_monthly') }}
    where category not in {{ non_spend }}
    group by month_start
)

select
    s.month_start,
    format_date('%Y-%m', s.month_start) as month_label,
    extract(year from s.month_start) as year,
    s.income,
    s.salary_income,
    s.income - s.salary_income as other_income,
    s.spend,
    s.gross_spend,
    s.refunds,
    s.fixed_spend,
    s.extra_spend,
    s.regretted_spend,
    s.family_spend,
    s.spend - s.family_spend as spend_excl_family,
    s.invested,
    s.net_saved,
    s.savings_rate,
    s.extra_share,
    nullif(budget.spend_budget, 0) as spend_budget,
    avg(s.spend) over (order by s.month_start rows between 2 preceding and current row) as spend_3m_avg,
    sum(s.net_saved) over (order by s.month_start rows between unbounded preceding and current row)
        as cumulative_net_saved
from {{ ref('mart_monthly_summary') }} as s
left join budget on budget.month_start = s.month_start
