# github-pulse-warehouse

A small analytics warehouse on public GitHub activity, built with dbt. It runs on DuckDB for free on a laptop. Snowflake, S3 and Airflow come in later milestones.

**Status: Milestone 1 of 4 done** (ingestion, staging layer, data tests, CI). See [MILESTONES.md](docs/MILESTONES.md).

```mermaid
flowchart LR
    A[GitHub Archive<br/>hourly JSON] -->|ingest.py| B[(Parquet<br/>one file per hour)]
    B --> C[dbt staging<br/>+ data tests]
    C -.-> D[dbt marts<br/>star schema]
    B -.-> E[(S3 + Snowflake)]
    F[Airflow] -.-> C
```

Solid lines work today. Dotted lines are planned.

## Run it

Needs Python 3.12. The environment takes about 460 MB of disk.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python tasks.py ingest --start 2026-12-19 --end 2026-12-22
python tasks.py build
python tasks.py test
```

`ingest` can be run again safely: hours already landed are skipped, and the raw JSON is deleted once each hour is converted.

## Results

From a run on 2026-12-23 with the commands above (hours 0, 6, 12 and 18 of each day):

| Measure | Value | From |
|---|---|---|
| Events loaded | 82,427 | `ingest`, 16 hourly files |
| Distinct repositories | 55,137 | query on the landed files |
| Repositories renamed in the window | 33 | query on the landed files |
| Raw download | 81 MB | `ingest` |
| Size on disk as slim Parquet | 3.2 MB | `du -sh data` |
| dbt data tests | 14 passing | `build` |
| `dbt build` time | 0.48 s | `build` |

## Data quality

- Keys are unique and not null, both in the source and in staging.
- Every event must fall inside the hour named by the file it came from.
- An unknown event type gives a warning, not a failure, because GitHub can add new types.
- CI also builds a deliberately broken dataset and checks that `dbt build` stops on it.

## Limits

- **The feed is partial.** In the sampled data some hours have no push events at all, so counts must not be read as total GitHub activity.
- Four sampled hours per day, not full days.
- Nothing runs in the cloud yet, so this does not show Snowflake, S3, Terraform or Airflow.

## Data

[GitHub Archive](https://www.gharchive.org/), a public record of GitHub events. Its [repository](https://github.com/igrigorik/gharchive.org#licenses) licenses the code under MIT and the website content under CC-BY-4.0. It does not state a separate licence for the event data, which comes from GitHub's public API. No event data is stored in this repo; CI uses made-up events.
