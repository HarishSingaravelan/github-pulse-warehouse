-- Ready for a dashboard: activity per day and kind of event.
select
    facts.date_day,
    kinds.event_group,
    count(*) as event_count,
    count(distinct repos.repo_id) as repo_count,
    count(distinct facts.actor_id) as actor_count
from {{ ref('fct_events') }} as facts
inner join {{ ref('dim_event_type') }} as kinds on facts.event_type = kinds.event_type
inner join {{ ref('dim_repo') }} as repos on facts.repo_key = repos.repo_key
group by facts.date_day, kinds.event_group
