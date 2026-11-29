-- The Settings tab as one typed row.
select
    max(if(key = 'family_monthly_budget', safe_cast(value as int64), null)) as family_monthly_budget,
    max(if(key = 'base_salary', safe_cast(value as int64), null)) as base_salary,
    max(if(key = 'bonus_savings_pct', safe_cast(value as float64), null)) as bonus_savings_pct,
    max(if(key = 'envelope_alert_pcts', value, null)) as envelope_alert_pcts,
    max(if(key = 'digest_time_ict', value, null)) as digest_time_ict
from {{ latest_snapshot('raw', 'settings') }}
