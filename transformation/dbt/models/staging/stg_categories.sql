-- Category > subcategory pairs from the MASTERLIST tab (the single source of truth).
select distinct
    category,
    subcategories as sub_category,
    case category
        when 'Income' then 'income'
        when 'Debt' then 'debt'
        when 'Savings & Investing' then 'saving'
        else 'expense'
    end as category_type
from {{ latest_snapshot('raw', 'masterlist') }}
