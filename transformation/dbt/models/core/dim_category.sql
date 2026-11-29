select category, sub_category, category_type
from {{ ref('stg_categories') }}
