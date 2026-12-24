select distinct
    event_type,
    case
        when event_type in ('PushEvent', 'CreateEvent', 'DeleteEvent') then 'code'
        when event_type like 'PullRequest%' then 'pull request'
        when
            event_type in (
                'IssuesEvent', 'IssueCommentEvent', 'DiscussionEvent', 'CommitCommentEvent'
            )
            then 'discussion'
        when event_type in ('WatchEvent', 'ForkEvent') then 'interest'
        else 'project'
    end as event_group
from {{ ref('stg_github__events') }}
