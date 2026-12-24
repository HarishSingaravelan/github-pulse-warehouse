with days as (
    select distinct event_date as date_day
    from {{ ref('stg_github__events') }}
)

select
    date_day,
    extract(year from date_day) as year_number,
    extract(month from date_day) as month_number,
    extract(day from date_day) as day_of_month,
    dayname(date_day) as day_name,
    dayname(date_day) in ('Saturday', 'Sunday', 'Sat', 'Sun') as is_weekend
from days
