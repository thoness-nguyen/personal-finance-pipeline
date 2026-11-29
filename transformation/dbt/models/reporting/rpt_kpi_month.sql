-- One row: the headline numbers for this month (dashboard page "This Month").
-- Spending envelopes exclude Savings & Investing and Debt (those are plans, not spending).
{% set non_spend = "('Savings & Investing', 'Debt', 'Income')" %}
with cur as (
    select
        date_trunc(current_date('{{ var("time_zone") }}'), month) as month_start,
        extract(day from current_date('{{ var("time_zone") }}')) as days_elapsed,
        extract(day from last_day(current_date('{{ var("time_zone") }}'))) as days_in_month
),

summary as (select * from {{ ref('mart_monthly_summary') }}),

env as (
    select
        sum(if(category not in {{ non_spend }}, budgeted, 0)) as spend_budget,
        sum(if(category not in {{ non_spend }} and budgeted > 0, spent_mtd, 0)) as budgeted_spent,
        sum(if(category not in {{ non_spend }}, projected_eom, 0)) as projected_spend,
        countif(status = 'over') as envelopes_over,
        countif(status in ('warn', 'projected_over')) as envelopes_at_risk
    from {{ ref('mart_envelope_status_mtd') }}
),

prev as (
    select
        max(if(s.month_start = date_sub(cur.month_start, interval 1 month), s.spend, null)) as prev_month_spend,
        avg(if(s.month_start between date_sub(cur.month_start, interval 3 month)
                                 and date_sub(cur.month_start, interval 1 month), s.spend, null)) as avg_spend_prev_3m
    from summary as s
    cross join cur
)

select
    cur.month_start,
    format_date('%b %Y', cur.month_start) as month_label,
    cur.days_elapsed,
    cur.days_in_month,
    coalesce(s.income, 0) as income,
    coalesce(s.spend, 0) as spend,
    coalesce(s.extra_spend, 0) as extra_spend,
    coalesce(s.regretted_spend, 0) as regretted_spend,
    coalesce(s.family_spend, 0) as family_spend,
    coalesce(s.invested, 0) as invested,
    s.savings_rate,
    s.extra_share,
    env.spend_budget,
    env.budgeted_spent,
    -- spending in categories that have an envelope vs those envelopes (unbudgeted spend excluded)
    safe_divide(env.budgeted_spent, nullif(env.spend_budget, 0)) as budget_used_pct,
    env.projected_spend,
    safe_divide(env.projected_spend, nullif(env.spend_budget, 0)) as projected_vs_budget,
    env.envelopes_over,
    env.envelopes_at_risk,
    prev.prev_month_spend,
    prev.avg_spend_prev_3m,
    safe_divide(env.projected_spend - prev.avg_spend_prev_3m, nullif(prev.avg_spend_prev_3m, 0))
        as projected_vs_prev_3m
from cur
left join summary as s on s.month_start = cur.month_start
cross join env
cross join prev
