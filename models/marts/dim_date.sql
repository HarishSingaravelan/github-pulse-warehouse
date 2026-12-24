with days as (
    select distinct event_date as date_day
    from {{ ref('stg_github__events') }}
)

select
    date_day,
    extract(year from date_day) as year_number,
    extract(month from date_day) as month_number,
    extract(day from date_day) as day_of_month,
    -- DuckDB returns 'Saturday' and Snowflake 'Sat', so keep three letters on both.
    left(dayname(date_day), 3) as day_name,
    left(dayname(date_day), 3) in ('Sat', 'Sun') as is_weekend
from days
