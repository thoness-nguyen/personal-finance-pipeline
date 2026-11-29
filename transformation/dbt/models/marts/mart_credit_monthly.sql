-- Credit card: purchased vs paid per month and the running balance owed.
-- Ver1.1 history before the SC card (Cake credit, 2023-24) is included as recorded.
with m as (
    select
        month_start,
        sum(if(transaction_type = 'credit_purchase', amount, 0)) as purchased,
        sum(if(transaction_type = 'credit_payment', amount, 0)) as paid,
        sum(card_effect) as net_change
    from {{ ref('fct_transactions') }}
    where transaction_type in ('credit_purchase', 'credit_payment')
    group by month_start
)

select
    month_start,
    purchased,
    paid,
    net_change,
    sum(net_change) over (order by month_start rows between unbounded preceding and current row)
        as running_outstanding
from m
