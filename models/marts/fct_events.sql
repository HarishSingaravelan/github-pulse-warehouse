{{ config(
    materialized='incremental',
    unique_key='event_id',
    incremental_strategy='delete+insert'
) }}

-- One row per event, joined to the repo name that was current when it happened.
with events as (
    select * from {{ ref('stg_github__events') }}
    {% if is_incremental() %}
        -- Work out what is new by file, not by time, so an old hour that arrives late
        -- is still loaded. Then redo every event of the repos in those files, because
        -- a late event can change where a repo's name periods begin.
        where repo_id in (
            select new_files.repo_id
            from {{ ref('stg_github__events') }} as new_files
            where new_files.source_file not in (select loaded.source_file from {{ this }} as loaded)
        )
    {% endif %}
)

select
    events.event_id,
    events.event_date as date_day,
    events.event_type,
    repos.repo_key,
    events.actor_id,
    events.event_at,
    events.event_action,
    events.item_number,
    events.source_file
from events
inner join {{ ref('dim_repo') }} as repos
    on
        events.repo_id = repos.repo_id
        and events.event_at >= repos.valid_from
        and (events.event_at < repos.valid_to or repos.valid_to is null)
