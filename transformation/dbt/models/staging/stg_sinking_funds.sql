select
    fund,
    payment_amount,
    currency,
    fx_rate_to_vnd,
    payments_left,
    months_between_payments,
    total_vnd,
    monthly_contribution_vnd,
    next_due_date,
    active as is_active,
    note
from {{ latest_snapshot('raw', 'sinking_funds') }}
