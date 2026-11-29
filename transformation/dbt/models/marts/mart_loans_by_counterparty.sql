-- Money lent and borrowed per person, and what is still open.
select
    coalesce(counterparty, '(unknown)') as counterparty,
    sum(if(transaction_type = 'loan_given', amount, 0)) as lent,
    sum(if(transaction_type = 'loan_repayment_in', amount, 0)) as repaid_to_me,
    sum(if(transaction_type = 'loan_received', amount, 0)) as borrowed,
    sum(if(transaction_type = 'loan_repayment_out', amount, 0)) as repaid_by_me,
    sum(if(transaction_type = 'loan_given', amount, 0))
        - sum(if(transaction_type = 'loan_repayment_in', amount, 0)) as open_receivable,
    sum(if(transaction_type = 'loan_received', amount, 0))
        - sum(if(transaction_type = 'loan_repayment_out', amount, 0)) as open_payable,
    min(txn_date) as first_date,
    max(txn_date) as last_date,
    count(*) as txn_count
from {{ ref('fct_transactions') }}
where transaction_type in ('loan_given', 'loan_repayment_in', 'loan_received', 'loan_repayment_out')
group by 1
