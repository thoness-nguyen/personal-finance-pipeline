-- One row per money movement. A transfer_out with TO_ACCOUNT also produces its
-- transfer_in leg here, so it is entered once in the sheet.
--
-- cash_effect     change to the account's cash (credit purchases move no cash)
-- spend_amount    counts toward spending: purchases add, refunds subtract;
--                 card bill payments are NOT spending (the purchase already was)
-- plan_amount     what is compared with a category envelope: spending, plus money moved
--                 into the investment account and loan repayments for those envelopes.
--                 Moving money between your own bank accounts (e.g. SC -> ACB on the 1st)
--                 is not counted against any envelope.
-- card_effect     change to the credit card balance owed
with base as (
    select *, false as is_mirror_leg from {{ ref('stg_transactions') }}
),

mirror as (
    select
        concat(txn_id, '-in') as txn_id, txn_date, to_account as account, 'transfer_in' as transaction_type,
        spending_type, category, sub_category, amount, payment_method, note, is_regretted,
        account as to_account, counterparty, entry_source, updated_at, needs_review, source_tab,
        sheet_row, snapshot_date, true as is_mirror_leg
    from {{ ref('stg_transactions') }}
    where transaction_type = 'transfer_out' and to_account is not null
),

legs as (
    select * from base
    union all
    select * from mirror
)

select
    txn_id,
    txn_date,
    date_trunc(txn_date, month) as month_start,
    account,
    transaction_type,
    spending_type,
    category,
    sub_category,
    amount,
    payment_method,
    note,
    is_regretted,
    to_account,
    counterparty,
    is_mirror_leg,
    needs_review,
    source_tab,
    sheet_row,
    case
        when transaction_type in ('income', 'refund', 'transfer_in', 'loan_received', 'loan_repayment_in') then amount
        when transaction_type in ('expense', 'transfer_out', 'credit_payment', 'loan_given', 'loan_repayment_out') then -amount
        else 0
    end as cash_effect,
    case
        when transaction_type in ('expense', 'credit_purchase') then amount
        when transaction_type = 'refund' then -amount
        else 0
    end as spend_amount,
    case
        when transaction_type in ('expense', 'credit_purchase') then amount
        when transaction_type = 'refund' then -amount
        when transaction_type = 'transfer_out' and to_account = 'investment (Funds & Stocks)' then amount
        when transaction_type = 'loan_repayment_out' then amount
        else 0
    end as plan_amount,
    case
        when transaction_type = 'credit_purchase' then amount
        when transaction_type = 'credit_payment' then -amount
        else 0
    end as card_effect
from legs
