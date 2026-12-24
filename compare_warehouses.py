"""Check that DuckDB and Snowflake give the same answers, row by row.

Build both first, from the same landed files. Exits with an error on any difference.
"""

import os
import sys
from collections import Counter
from pathlib import Path

import duckdb

from load_snowflake import connect

DB = Path(os.environ.get("PULSE_DB", Path(__file__).parent / "data" / "warehouse.duckdb"))

# {p} is the schema prefix. repo_key is left out: it is a hash of a timestamp written as
# text, and the two databases write timestamps differently. The name it points to is compared.
QUERIES = {
    "fct_events": """
        select f.event_id, f.date_day, f.event_type, f.actor_id, f.event_at, f.event_action,
               f.item_number, f.source_file, r.repo_id, r.repo_name, r.valid_from, r.valid_to
        from {p}_marts.fct_events f join {p}_marts.dim_repo r on f.repo_key = r.repo_key""",
    "dim_repo": """
        select repo_id, repo_name, repo_owner, valid_from, valid_to, is_current
        from {p}_marts.dim_repo""",
    "dim_actor": "select actor_id, actor_login from {p}_marts.dim_actor",
    "dim_event_type": "select event_type, event_group from {p}_marts.dim_event_type",
    "dim_date": """
        select date_day, year_number, month_number, day_of_month, day_name, is_weekend
        from {p}_marts.dim_date""",
    "mart_daily_activity": """
        select date_day, event_group, event_count, repo_count, actor_count
        from {p}_marts.mart_daily_activity""",
    "snap_repos": """
        select repo_id, repo_name, last_seen_at, dbt_valid_from, dbt_valid_to
        from {p}_snapshots.snap_repos""",
}


def main() -> None:
    different = 0
    with duckdb.connect(str(DB), read_only=True) as duck, connect() as con, con.cursor() as snow:
        for name, sql in QUERIES.items():
            a = Counter(duck.execute(sql.format(p="main")).fetchall())
            b = Counter(tuple(r) for r in snow.execute(sql.format(p="dbt")).fetchall())
            only_duck, only_snow = a - b, b - a
            bad = only_duck.total() + only_snow.total()
            different += bad
            print(f"{name:<20} {a.total():>7,} {b.total():>7,}  {bad} different")
            for side, rows in (("DuckDB", only_duck), ("Snowflake", only_snow)):
                for row in list(rows)[:2]:
                    print(f"    only in {side}: {row}")
    if different:
        sys.exit(f"{different} rows differ")


if __name__ == "__main__":
    main()
