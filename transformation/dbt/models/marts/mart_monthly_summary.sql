-- Income, spending and savings per month.
with tx as (
    select * from {{ ref('fct_transactions') }} where not is_mirror_leg
)

select
    month_start,
    sum(if(transaction_type = 'income', amount, 0)) as income,
    sum(if(transaction_type = 'income' and sub_category = 'Salary', amount, 0)) as salary_income,
    sum(if(transaction_type in ('expense', 'credit_purchase'), amount, 0)) as gross_spend,
    sum(if(transaction_type = 'refund', amount, 0)) as refunds,
    sum(spend_amount) as spend,
    sum(if(transaction_type in ('expense', 'credit_purchase') and spending_type = 'fixed', amount, 0)) as fixed_spend,
    sum(if(transaction_type in ('expense', 'credit_purchase') and spending_type = 'extra', amount, 0)) as extra_spend,
    sum(if(transaction_type in ('expense', 'credit_purchase') and is_regretted, amount, 0)) as regretted_spend,
    sum(if(category = 'Family', spend_amount, 0)) as family_spend,
    sum(if(transaction_type = 'transfer_out' and to_account = 'investment (Funds & Stocks)', amount, 0)) as invested,
    sum(if(transaction_type = 'income', amount, 0)) - sum(spend_amount) as net_saved,
    safe_divide(sum(if(transaction_type = 'income', amount, 0)) - sum(spend_amount),
                nullif(sum(if(transaction_type = 'income', amount, 0)), 0)) as savings_rate,
    safe_divide(sum(if(transaction_type in ('expense', 'credit_purchase') and spending_type = 'extra', amount, 0)),
                nullif(sum(if(transaction_type in ('expense', 'credit_purchase'), amount, 0)), 0)) as extra_share,
    countif(transaction_type in ('expense', 'credit_purchase')) as spend_txn_count
from tx
group by month_start
