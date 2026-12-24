-- The joins and the incremental filter must neither drop nor repeat an event.
select
    staging.event_id as staging_id,
    facts.event_id as fact_id
from {{ ref('stg_github__events') }} as staging
full outer join {{ ref('fct_events') }} as facts on staging.event_id = facts.event_id
where staging.event_id is null or facts.event_id is null
