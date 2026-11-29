select
    d as date_day,
    date_trunc(d, month) as month_start,
    extract(year from d) as year,
    extract(month from d) as month,
    extract(dayofweek from d) as day_of_week,  -- 1 = Sunday
    format_date('%a', d) as day_name
from unnest(generate_date_array(
    date '{{ var("first_month") }}',
    date_add(current_date('{{ var("time_zone") }}'), interval 1 year)
)) as d
