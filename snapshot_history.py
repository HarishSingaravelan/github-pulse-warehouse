"""Run the repo snapshot once per landed day, oldest first.

A snapshot only records what it sees when it runs. Loading four days and taking one
snapshot would lose the older names. Days already covered are skipped, because going
back in time would record renames that never happened.
"""

import os
import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).parent
RAW = Path(os.environ.get("PULSE_RAW", ROOT / "data" / "raw" / "events"))
DB = Path(os.environ.get("PULSE_DB", ROOT / "data" / "warehouse.duckdb"))


def last_day_in_snowflake() -> str:
    from snowflake.connector.errors import ProgrammingError

    from load_snowflake import connect

    schema = os.environ.get("PULSE_SF_SCHEMA", "dbt")
    sql = f"select to_varchar(max(last_seen_at)::date) from {schema}_snapshots.snap_repos"
    with connect() as con, con.cursor() as cur:
        try:
            return cur.execute(sql).fetchone()[0] or ""
        except ProgrammingError as e:
            if e.errno == 2003:  # the snapshot table does not exist yet
                return ""
            raise


def last_day_covered() -> str:
    if os.environ.get("PULSE_TARGET") == "snowflake":
        return last_day_in_snowflake()
    if not DB.exists():
        return ""
    with duckdb.connect(str(DB), read_only=True) as con:
        try:
            sql = "select max(last_seen_at)::date::varchar from main_snapshots.snap_repos"
            return con.execute(sql).fetchone()[0] or ""
        except duckdb.CatalogException:
            return ""


def main() -> None:
    days = sorted(p.name.split("=")[1] for p in RAW.glob("event_date=*"))
    done = last_day_covered()
    for day in (d for d in days if d > done):
        print(f"snapshot as of {day}", flush=True)
        cmd = [sys.executable, "-c", "from dbt.cli.main import cli; cli()", "--quiet", "build"]
        cmd += ["--select", "+snap_repos", "--vars", f"{{as_of: '{day}'}}"]
        # Skip tests that also need tables which are not built yet.
        cmd += ["--indirect-selection", "cautious"]
        code = subprocess.call(cmd, cwd=ROOT)
        if code:
            sys.exit(code)


if __name__ == "__main__":
    main()
