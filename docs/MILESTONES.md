# Milestones

| # | What | Status |
|---|---|---|
| 1 | Ingestion, staging layer, data tests, CI | Done |
| 2 | Star schema, incremental fact table, repo name history (SCD Type 2) | Done |
| 3 | Airflow pipeline with retries and failure alerts | Done, run locally |
| 4 | S3 and Snowflake with Terraform | Code written and validated, **never applied** |

## What milestone 4 still needs

1. A Snowflake trial account. It lasts 30 days, so start it only when ready to finish this in one go.
2. Approval to use S3. Storage for this dataset is a few megabytes, but this AWS account has no free tier.
3. An upload step in `ingest/ingest.py`, a `snowflake` target in `profiles.yml`, and a `COPY INTO` for the raw table.
4. A check that the SQL runs on Snowflake. It has only ever run on DuckDB.
