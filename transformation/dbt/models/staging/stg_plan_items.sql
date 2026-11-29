-- Category envelopes per month. Rows with no or zero budget are ignored.
select
    date(year, month, 1) as month_start,
    category,
    budgeted,
    note
from {{ latest_snapshot('raw', 'plan_items') }}
where budgeted > 0
