-- SCD Type 2: one row per repo per name.
select
    repo_id,
    repo_name,
    repo_owner,
    valid_from,
    valid_to,
    md5(concat(repo_id, '|', valid_from)) as repo_key,
    valid_to is null as is_current
from {{ ref('int_repo_versions') }}
