-- Every transaction from both sheet versions, latest snapshot only.
-- Ver1.1 (converted) covers Oct 2023 - Apr 2026; Ver1.2 covers May 2026 onward.
with v12 as (
    select
        txn_id, date as txn_date, account, transaction_type, spending_type, category, sub_category,
        amount, type_payment as payment_method, note, regretted as is_regretted, to_account,
        counterparty, entry_source, updated_at,
        false as needs_review, 'Daily_Expense_Ver1.2' as source_tab, sheet_row, snapshot_date
    from {{ latest_snapshot('raw', 'daily_expense') }}
),

v11 as (
    select
        txn_id, date as txn_date, account, transaction_type, spending_type, category, sub_category,
        amount, type_payment as payment_method, note, regretted as is_regretted, to_account,
        counterparty, entry_source, updated_at,
        coalesce(needs_review, false) as needs_review, 'Daily_Expense_Ver1.1' as source_tab, sheet_row,
        snapshot_date
    from {{ latest_snapshot('raw', 'daily_expense_v11_std') }}
)

select * from v12
union all
select * from v11
