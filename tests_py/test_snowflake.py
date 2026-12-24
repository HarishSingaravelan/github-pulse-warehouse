"""The hard cases again, on a real Snowflake account and made-up data.

Skipped unless PULSE_SF_ACCOUNT is set. Each test works in its own schemas and drops them.
"""

import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from make_fixture import build

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytestmark = pytest.mark.skipif("PULSE_SF_ACCOUNT" not in os.environ, reason="needs Snowflake")


class Warehouse:
    def __init__(self, tmp: Path):
        self.raw = tmp / "raw"
        self.name = f"test_{uuid.uuid4().hex[:8]}"
        self.env = {
            **os.environ,
            "PULSE_TARGET": "snowflake",
            "PULSE_RAW": str(self.raw),
            "PULSE_SF_RAW": f"{self.name}_raw",
            "PULSE_SF_SCHEMA": self.name,
            "DBT_PROFILES_DIR": str(ROOT),
            "DBT_TARGET_PATH": str(tmp / "target"),
            "DBT_LOG_PATH": str(tmp / "logs"),
        }

    def run(self, *args: str) -> subprocess.CompletedProcess:
        cmd = [sys.executable, *args]
        return subprocess.run(
            cmd, cwd=ROOT, env=self.env, capture_output=True, text=True, encoding="utf-8"
        )

    def load(self) -> str:
        result = self.run("load_snowflake.py")
        assert result.returncode == 0, result.stderr
        return result.stdout

    def dbt(self, *args: str) -> subprocess.CompletedProcess:
        return self.run("-c", "from dbt.cli.main import cli; cli()", *args)

    def query(self, sql: str) -> list:
        from load_snowflake import connect

        with connect() as con, con.cursor() as cur:
            return cur.execute(sql.format(s=self.name)).fetchall()


@pytest.fixture
def warehouse(tmp_path):
    w = Warehouse(tmp_path)
    yield w
    for part in ("raw", "staging", "marts", "snapshots"):
        w.query(f"drop schema if exists {{s}}_{part}")
    w.query("drop schema if exists {s}")


FACT = """
    select f.event_id, r.repo_name, r.valid_from, r.valid_to
    from {s}_marts.fct_events f join {s}_marts.dim_repo r on f.repo_key = r.repo_key order by 1
"""


def test_late_file_gives_the_same_result_as_a_full_rebuild(warehouse):
    build(warehouse.raw, skip=(("2026-01-01", 0),))
    assert "3 files loaded, 120 new rows" in warehouse.load()
    assert warehouse.dbt("build").returncode == 0
    # Only the late file is new; the other three must not be loaded twice.
    late = warehouse.raw / "event_date=2026-01-01" / "hour_00.parquet"
    kept = {p: p.read_bytes() for p in warehouse.raw.rglob("*.parquet")}
    build(warehouse.raw)
    for path, data in kept.items():
        path.write_bytes(data)
    assert late.exists() and "1 files loaded, 40 new rows, 160 in table" in warehouse.load()
    result = warehouse.dbt("build")
    assert result.returncode == 0, result.stdout
    incremental = warehouse.query(FACT)
    assert warehouse.dbt("build", "--full-refresh").returncode == 0
    assert len(incremental) == 160 and incremental == warehouse.query(FACT)


def test_snapshot_keeps_the_old_name(warehouse):
    build(warehouse.raw)
    warehouse.load()
    for _ in range(2):  # the second run must change nothing
        result = warehouse.run("snapshot_history.py")
        assert result.returncode == 0, result.stdout + result.stderr
        rows = warehouse.query(
            "select repo_name, dbt_valid_to is null from {s}_snapshots.snap_repos"
            " where repo_id = 1 order by dbt_valid_from"
        )
        assert rows == [("org/old-name", False), ("org/new-name", True)]


def test_build_stops_on_bad_data(warehouse):
    build(warehouse.raw, bad=True)
    warehouse.load()
    result = warehouse.dbt("build")
    assert result.returncode == 1
    assert "source_not_null_github_archive_events_repo_id" in result.stdout
    tables = (
        warehouse.query("show tables in schema {s}_marts")
        if warehouse.query("show schemas like '{s}_marts'")
        else []
    )
    assert not tables, "nothing may reach the marts"
