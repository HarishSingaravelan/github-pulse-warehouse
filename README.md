# github-pulse-warehouse

A small analytics warehouse on public GitHub activity: hourly files are landed as Parquet, modelled into a star schema with dbt, tested, and run daily by Airflow. The same models run on **DuckDB** (free, on a laptop) and on **Snowflake**, and give the same rows on both.

```mermaid
flowchart LR
    A[GitHub Archive<br/>hourly JSON] -->|ingest.py| B[(Parquet<br/>one file per hour)]
    B -->|DuckDB reads<br/>the files| C[stg_github__events]
    B -->|PUT| S[(Snowflake<br/>stage)] -->|COPY INTO| R[(raw.events)] --> C
    C --> D[int_repo_versions] --> E[dim_repo<br/>name history]
    C --> F[int_repos_current] --> G[snap_repos<br/>dbt snapshot]
    C --> H[dim_date, dim_actor,<br/>dim_event_type]
    C --> I[fct_events<br/>incremental]
    E --> I
    I --> J[mart_daily_activity]
    E --> J
    H --> J
```

Airflow runs `ingest`, `snapshot` and `dbt build` each day. On Snowflake it adds a `load` step after `ingest`.

## Results

From a run on 2026-12-23 over 4 days of data (2026-12-19 to 2026-12-22, hours 0, 6, 12 and 18):

| Measure | Value | From |
|---|---|---|
| Events in `fct_events` | 82,427 | `build` |
| Rows in `dim_repo` / `dim_actor` | 55,172 / 40,498 | `build` |
| Repos renamed in the window | 33 | `dim_repo` |
| dbt data tests | 36, all passing | `build` |
| Full `dbt build` | 2.8 s | `build` |
| Second build with no new data | 0 rows added | `build` |
| Raw download / slim Parquet | 81 MB / 3.2 MB | `ingest` |

### DuckDB and Snowflake, compared row by row

The same files were built on both on 2026-12-24. `python tasks.py compare` reads every row back from both and fails on any difference.

| Table | DuckDB rows | Snowflake rows | Different |
|---|---|---|---|
| `fct_events`, with repo name and dates | 82,427 | 82,427 | 0 |
| `dim_repo` | 55,172 | 55,172 | 0 |
| `dim_actor` | 40,498 | 40,498 | 0 |
| `snap_repos` | 55,169 | 55,169 | 0 |
| `dim_event_type`, `dim_date`, `mart_daily_activity` | 16, 4, 18 | 16, 4, 18 | 0 |

| On Snowflake (X-Small warehouse) | Value |
|---|---|
| Load 16 files, 82,427 rows | 6.6 s |
| Load again | 0 rows added |
| Full rebuild, 9 models, 1 snapshot and 36 tests | 11.0 s (DuckDB: 2.6 s) |
| Airflow, two days in a row, all steps | 33 s and 39 s |

DuckDB is faster here because the data is tiny and there is no network. Snowflake is worth it when the data outgrows one machine or many people need it.

## Design choices

**Repo names change, so the key is `repo_id`.** `dim_repo` keeps one row per name, with the dates it was valid (SCD Type 2). Each event links to the name the repo had at that moment.

**The history comes from the events, not from the snapshot.** A daily snapshot only sees the last name of each day. On this data the snapshot caught 31 of the 33 renamed repos, while `dim_repo` has all 33. Both are here so they can be compared.

**Late files are handled.** The incremental model looks for files it has not loaded yet, not for events newer than the last one, so an old hour that arrives late is still picked up. A late event can also change when a name period starts, so all events of the affected repos are redone. A test checks that the result equals a full rebuild.

**Files are loaded once.** `PUT` copies new files to a Snowflake stage and `COPY INTO` loads them. Snowflake remembers which files a table has loaded, so a retry adds nothing.

**The pipeline is not an admin.** Terraform creates a separate user with its own role. It signs in with a key and has no password. It can use one small warehouse and create schemas in one database. When tested, Snowflake refused its attempts to create a warehouse, a database or a user, to resize the warehouse, and to give itself the admin role. The warehouse switches off after 60 idle seconds and stops at 10 credits a month.

**Bad data stops early.** `dbt build` tests each model before building the next. CI builds a deliberately broken dataset and checks that it fails.

## Run it

Needs Python 3.12. The environment takes about 510 MB of disk.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python tasks.py ingest --start 2026-12-19 --end 2026-12-22
python tasks.py history
python tasks.py build
python tasks.py test
```

Run `history` before the first `build`. It takes one snapshot per day, oldest first; otherwise the old names are lost.

**Snowflake.** You need an account, an admin login and [Terraform](https://developer.hashicorp.com/terraform/install). Make a key pair for the pipeline user, outside the repo:

```
openssl genrsa 2048 | openssl pkcs8 -topk8 -nocrypt -out github_pulse.p8
openssl rsa -in github_pulse.p8 -pubout -out github_pulse.pub
```

Create the warehouse, database, role and user. The admin signs in through the browser:

```
export SNOWFLAKE_ORGANIZATION_NAME=... SNOWFLAKE_ACCOUNT_NAME=... SNOWFLAKE_USER=... SNOWFLAKE_ROLE=ACCOUNTADMIN
export SNOWFLAKE_AUTHENTICATOR=OAUTH_AUTHORIZATION_CODE
export SNOWFLAKE_OAUTH_CLIENT_ID=LOCAL_APPLICATION SNOWFLAKE_OAUTH_CLIENT_SECRET=LOCAL_APPLICATION
export TF_VAR_public_key="$(grep -v -- '-----' github_pulse.pub | tr -d '\r\n')"
cd terraform/snowflake && terraform init && terraform apply
```

`LOCAL_APPLICATION` is Snowflake's built-in app for desktop sign-in, not a secret. Then load and build:

```
export PULSE_TARGET=snowflake PULSE_SF_ACCOUNT=<org>-<account> PULSE_SF_KEY=/path/to/github_pulse.p8
python tasks.py load
python tasks.py history
python tasks.py build
python tasks.py compare
```

On Linux the key must be readable only by you (`chmod 600`), or the driver refuses it. With `PULSE_SF_ACCOUNT` set, `python tasks.py test` also runs three tests on Snowflake, in schemas that it drops afterwards. `terraform destroy` removes everything, including the data.

**Airflow** needs Linux or WSL2. Keep it in its own environment, apart from dbt.

```
export PULSE_HOME=/path/to/github-pulse-warehouse
export PULSE_PYTHON=/path/to/dbt-env/bin/python
export AIRFLOW__CORE__DAGS_FOLDER=$PULSE_HOME/dags
airflow db migrate
airflow dags test github_pulse
```

Tested with Airflow 3.4.1: two days run one after the other, one run with the default date, and one forced failure, which retried twice and then raised the alert. On Snowflake: two days run one after the other.

## Limits

- **The feed is partial.** Some hours have no push events at all, so counts must not be read as total GitHub activity.
- Four sampled hours per day, not full days.
- **S3 has not been used.** Files go straight to a Snowflake stage. The code in `terraform/s3` passes `terraform validate` but was never applied.
- Snowflake was a 30-day trial account and a small dataset. It shows that the pipeline works there, not how it behaves at scale.
- CI has no Snowflake login. It runs the pipeline on DuckDB and only checks the Snowflake SQL and settings.
- Airflow was run with `airflow dags test`, not as a deployed scheduler.

What is left is in [MILESTONES.md](docs/MILESTONES.md).

## Data

[GitHub Archive](https://www.gharchive.org/), a public record of GitHub events. Its [repository](https://github.com/igrigorik/gharchive.org#licenses) licenses the code under MIT and the website content under CC-BY-4.0. It does not state a separate licence for the event data, which comes from GitHub's public API. No event data is stored in this repo; CI uses made-up events.
