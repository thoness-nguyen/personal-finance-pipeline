-- Monthly fixed budget and savings target. A zero FIXED_BUDGET means "not set".
select
    date(year, month, 1) as month_start,
    nullif(fixed_budget, 0) as fixed_budget,
    nullif(savings_target, 0) as savings_target,
    note
from {{ latest_snapshot('raw', 'monthly_plans') }}
