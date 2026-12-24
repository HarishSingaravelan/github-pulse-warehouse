-- SCD Type 1: only the latest login is kept.
select
    actor_id,
    actor_login
from {{ ref('stg_github__events') }}
qualify row_number() over (partition by actor_id order by event_at desc, event_id desc) = 1
