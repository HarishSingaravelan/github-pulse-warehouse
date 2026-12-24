-- An event must fall inside the hour named by the file it came from, for example
-- 2026-12-21-6.json.gz. Rows returned here are failures.
select
    event_id,
    event_at,
    source_file
from {{ ref('stg_github__events') }}
where
    source_file
    != concat(event_date, '-', extract(hour from event_at), '.json.gz')
