-- The latest name of each repo, using events up to and including the `as_of` day.
-- This is what the snapshot reads, one day at a time.
select
    repo_id,
    repo_name,
    repo_owner,
    event_at as last_seen_at
from {{ ref('stg_github__events') }}
{% if var('as_of', none) %}
    where event_date <= cast('{{ var("as_of") }}' as date)
{% endif %}
qualify row_number() over (partition by repo_id order by event_at desc, event_id desc) = 1
