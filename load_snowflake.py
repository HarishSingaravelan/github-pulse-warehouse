"""Copy the landed Parquet files into Snowflake.

Two steps: PUT sends new files to a stage (Snowflake's own file storage), then
COPY INTO loads them into a table. Snowflake remembers which files a table has
already loaded, so running this twice adds nothing.
"""

import os
from pathlib import Path

import snowflake.connector

ROOT = Path(__file__).parent
RAW = Path(os.environ.get("PULSE_RAW", ROOT / "data" / "raw" / "events")).resolve()
SCHEMA = os.environ.get("PULSE_SF_RAW", "raw")

TABLE = f"""
create table if not exists {SCHEMA}.events (
    event_id varchar,
    event_type varchar,
    created_at timestamp_ntz,
    actor_id number,
    actor_login varchar,
    repo_id number,
    repo_name varchar,
    org_id number,
    org_login varchar,
    action varchar,
    item_number number,
    source_file varchar,
    loaded_at timestamp_ntz
)
"""


def connect() -> snowflake.connector.SnowflakeConnection:
    return snowflake.connector.connect(
        account=os.environ["PULSE_SF_ACCOUNT"],
        user="GITHUB_PULSE_SVC",
        authenticator="SNOWFLAKE_JWT",
        private_key_file=os.environ["PULSE_SF_KEY"],
        role="GITHUB_PULSE_ROLE",
        warehouse="GITHUB_PULSE_WH",
        database="GITHUB_PULSE",
        session_parameters={"QUERY_TAG": "github-pulse load"},
        enable_server_session_keep_alive_auto_detection=False,  # nothing runs after we close
    )


def main() -> None:
    days = sorted(RAW.glob("event_date=*"))
    with connect() as con, con.cursor() as cur:
        cur.execute(f"create schema if not exists {SCHEMA}")
        # Without use_logical_type, Parquet timestamps are read as plain numbers.
        cur.execute(
            f"create stage if not exists {SCHEMA}.events_stage"
            " file_format = (type = parquet use_logical_type = true)"
        )
        cur.execute(TABLE)
        sent = 0
        for day in days:
            cur.execute(
                f"put 'file://{day.as_posix()}/*.parquet' @{SCHEMA}.events_stage/{day.name}"
                " auto_compress = false overwrite = false"
            )
            sent += sum(row[6] == "UPLOADED" for row in cur.fetchall())
        cur.execute(
            f"copy into {SCHEMA}.events from @{SCHEMA}.events_stage"
            " match_by_column_name = case_insensitive on_error = abort_statement"
        )
        # With nothing new to load, COPY returns one row with a message instead.
        loaded = [row for row in cur.fetchall() if len(row) > 1]
        total = cur.execute(f"select count(*) from {SCHEMA}.events").fetchone()[0]
    rows = sum(row[3] for row in loaded)
    print(f"{sent} files sent, {len(loaded)} files loaded, {rows:,} new rows, {total:,} in table")


if __name__ == "__main__":
    main()
