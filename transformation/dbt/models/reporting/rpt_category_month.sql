-- Category spend per month vs its previous 3-month average (Trends page).
select
    month_start,
    format_date('%Y-%m', month_start) as month_label,
    category,
    spend,
    avg_prev_3_months,
    spend_same_month_last_year,
    safe_divide(spend - avg_prev_3_months, nullif(avg_prev_3_months, 0)) as vs_prev_3m_pct
from {{ ref('mart_category_trends') }}
