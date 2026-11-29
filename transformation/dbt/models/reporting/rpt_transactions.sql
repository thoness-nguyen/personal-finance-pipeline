-- Every entry with readable columns (Transactions explorer page).
select
    txn_id,
    txn_date,
    month_start,
    format_date('%Y-%m', month_start) as month_label,
    format_date('%a', txn_date) as weekday,
    account,
    transaction_type,
    coalesce(spending_type, '') as spending_type,
    category,
    sub_category,
    amount,
    spend_amount,
    cash_effect,
    payment_method,
    note,
    is_regretted,
    needs_review,
    spend_amount != 0 as is_spending,
    source_tab
from {{ ref('fct_transactions') }}
where not is_mirror_leg
