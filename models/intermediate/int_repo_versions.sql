-- One row per period in which a repo kept the same name, found from the events.
with ordered as (
    select
        repo_id,
        repo_name,
        repo_owner,
        event_at,
        event_id,
        lag(repo_name) over (partition by repo_id order by event_at, event_id) as previous_name
    from {{ ref('stg_github__events') }}
),

name_changes as (
    select *
    from ordered
    where previous_name is null or previous_name != repo_name
)

select
    repo_id,
    repo_name,
    repo_owner,
    event_at as valid_from,
    lead(event_at) over (partition by repo_id order by event_at, event_id) as valid_to
from name_changes
