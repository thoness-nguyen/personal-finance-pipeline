-- Single entries far above what is normal for their subcategory.
-- "Normal" = geometric mean of that subcategory's other entries (leave-one-out), so the
-- outlier does not hide itself. Flag: >= 3 standard deviations on the log scale,
-- at least 8 other entries of history, and at least 300k.
with spend as (
    select txn_id, txn_date, category, sub_category, amount, note, spending_type, ln(amount) as la
    from {{ ref('fct_transactions') }}
    where transaction_type in ('expense', 'credit_purchase') and not is_mirror_leg and amount > 0
),

sums as (
    select category, sub_category, count(*) as n, sum(la) as s1, sum(la * la) as s2
    from spend
    group by category, sub_category
),

loo as (
    -- statistics of the *other* entries in the same subcategory
    select
        spend.*,
        sums.n - 1 as history_count,
        (sums.s1 - spend.la) / (sums.n - 1) as mu,
        (sums.s2 - spend.la * spend.la) / (sums.n - 1) as m2
    from spend
    join sums on sums.category = spend.category and sums.sub_category = spend.sub_category
    where sums.n - 1 >= 8
),

scored as (
    select *, sqrt(greatest(m2 - mu * mu, 0)) as sd from loo
)

select
    txn_id,
    txn_date,
    category,
    sub_category,
    amount,
    note,
    spending_type,
    history_count,
    cast(round(exp(mu)) as int64) as typical_amount,
    round(amount / exp(mu), 1) as times_typical,
    round((la - mu) / sd, 1) as z_score
from scored
where sd > 0 and (la - mu) / sd >= 3 and amount >= 300000
