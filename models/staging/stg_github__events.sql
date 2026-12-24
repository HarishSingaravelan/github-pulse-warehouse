-- One row per event, with clear names and types. No business logic here.
with source as (
    select * from {{ source('github_archive', 'events') }}
)

select
    event_id,
    event_type,
    action as event_action,
    created_at as event_at,
    cast(created_at as date) as event_date,
    actor_id,
    actor_login,
    repo_id,
    repo_name,
    org_id,
    org_login,
    item_number,
    source_file,
    loaded_at,
    split_part(repo_name, '/', 1) as repo_owner
from source
