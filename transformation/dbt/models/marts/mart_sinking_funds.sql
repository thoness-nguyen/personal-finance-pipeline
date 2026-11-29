-- Planned saving for known lumpy costs (Sinking_Funds tab).
select
    fund,
    is_active,
    payment_amount,
    currency,
    fx_rate_to_vnd,
    payments_left,
    months_between_payments,
    total_vnd,
    monthly_contribution_vnd,
    next_due_date,
    date_diff(next_due_date, current_date('{{ var("time_zone") }}'), day) as days_to_next_due,
    note
from {{ ref('stg_sinking_funds') }}
