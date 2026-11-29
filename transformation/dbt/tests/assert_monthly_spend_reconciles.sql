-- Monthly summary must add up to the transaction fact (no rows lost or double counted).
select
    (select sum(spend) from {{ ref('mart_monthly_summary') }}) as summary_total,
    (select sum(spend_amount) from {{ ref('fct_transactions') }} where not is_mirror_leg) as fact_total
from (select 1)
where (select sum(spend) from {{ ref('mart_monthly_summary') }})
   != (select sum(spend_amount) from {{ ref('fct_transactions') }} where not is_mirror_leg)
