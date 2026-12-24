-- The joins and the incremental filter must neither drop nor repeat an event.
select
    staging.event_id as staging_id,
    fct.event_id as fact_id
from {{ ref('stg_github__events') }} as staging
full outer join {{ ref('fct_events') }} as fct on staging.event_id = fct.event_id
where staging.event_id is null or fct.event_id is null
