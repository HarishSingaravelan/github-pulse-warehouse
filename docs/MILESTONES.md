# Milestones

## 1. Ingestion and staging (done)

Hourly files landed as Parquet, one staging model, data tests, CI.

## 2. Star schema (you write this)

This is the core of the project, so write it yourself first and then ask for a review.

| Model | One row per | Notes |
|---|---|---|
| `dim_date` | day | A warm-up. |
| `dim_event_type` | event type | Add a group, such as "code", "review" or "social". |
| `snap_repos` | version of a repo | Snapshot (SCD Type 2). Keeps the old name when a repo is renamed. |
| `dim_repo` | version of a repo | Built from the snapshot, with valid-from and valid-to. |
| `fct_events` | event | Incremental. Joins to the repo version that was current **when the event happened**. |

Hints:

- **Key on `repo_id`, never `repo_name`.** 33 repos in the sample changed name.
- A snapshot only records what it sees when it runs. Loading four days and running it once gives you one version per repo. How would you load so that renames are captured?
- For the incremental model, what happens if a file for an old hour arrives late? Is `event_at > max(event_at)` a safe filter?
- Test it: run the build twice. The row count must not change the second time.

Be ready to explain: fact vs. dimension, grain, surrogate keys, SCD Type 1 vs. 2, and when incremental is not worth it.

## 3. Snowflake and S3

Needs your decision first, because S3 on this AWS account is not free. Snowflake's trial is started by you.
Terraform for the bucket, IAM role and storage integration, then the same dbt project on Snowflake.

## 4. Orchestration

An Airflow DAG: ingest, then `dbt build`, with retries and an alert on failure.
The Docker images are large, so check disk space first.
