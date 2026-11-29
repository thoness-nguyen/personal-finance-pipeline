-- Spending rows whose category > subcategory is not in MASTERLIST. Warn only:
-- the sheet still has a few legacy rows; they show up here to be fixed.
{{ config(severity='warn') }}
select t.txn_id, t.category, t.sub_category
from {{ ref('fct_transactions') }} as t
left join {{ ref('dim_category') }} as c
    on c.category = t.category and c.sub_category = t.sub_category
where t.spend_amount != 0 and c.category is null
