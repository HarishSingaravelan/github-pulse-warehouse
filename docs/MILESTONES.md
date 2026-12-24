# Milestones

| # | What | Status |
|---|---|---|
| 1 | Ingestion, staging layer, data tests, CI | Done |
| 2 | Star schema, incremental fact table, repo name history (SCD Type 2) | Done |
| 3 | Airflow pipeline with retries and failure alerts | Done, run locally |
| 4 | Snowflake with Terraform: load, build, test, compare with DuckDB | Done, on a trial account |
| 5 | Load through S3 instead of straight to a stage | Code written and validated, **never applied** |

## What milestone 5 still needs

1. Approval to use S3. Storage for this dataset is a few megabytes, but this AWS account has no free tier.
2. An upload step in `ingest/ingest.py`, and an external stage in place of the internal one.
