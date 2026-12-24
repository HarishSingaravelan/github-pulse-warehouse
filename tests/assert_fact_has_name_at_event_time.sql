-- Each event must link to the repo name it was recorded with.
select
    staging.event_id,
    staging.repo_name,
    repos.repo_name as linked_name
from {{ ref('stg_github__events') }} as staging
inner join {{ ref('fct_events') }} as fct on staging.event_id = fct.event_id
inner join {{ ref('dim_repo') }} as repos on fct.repo_key = repos.repo_key
where staging.repo_name != repos.repo_name
