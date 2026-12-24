import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest
from make_fixture import build

ROOT = Path(__file__).resolve().parents[1]


def dbt(tmp_path: Path, *args: str) -> subprocess.CompletedProcess:
    env = {
        **os.environ,
        "PULSE_RAW": (tmp_path / "raw").as_posix(),
        "PULSE_DB": (tmp_path / "test.duckdb").as_posix(),
        "DBT_TARGET_PATH": str(tmp_path / "target"),
        "DBT_LOG_PATH": str(tmp_path / "logs"),
    }
    code = "from dbt.cli.main import cli; cli()"
    cmd = [sys.executable, "-c", code, *args, "--profiles-dir", str(ROOT)]
    return subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")


def query(tmp_path: Path, sql: str) -> list:
    with duckdb.connect(str(tmp_path / "test.duckdb"), read_only=True) as con:
        return con.execute(sql).fetchall()


FACT = """
    select f.event_id, r.repo_name, r.valid_from, r.valid_to
    from main_marts.fct_events f join main_marts.dim_repo r using (repo_key) order by 1
"""


def test_late_file_gives_the_same_result_as_a_full_rebuild(tmp_path):
    """The missing hour comes first in time, so it moves the start of every repo's history."""
    raw = tmp_path / "raw"
    build(raw, skip=(("2026-01-01", 0),))
    assert dbt(tmp_path, "build").returncode == 0
    assert query(tmp_path, "select count(*) from main_marts.fct_events") == [(120,)]
    build(raw)
    result = dbt(tmp_path, "build")
    assert result.returncode == 0, result.stdout
    incremental = query(tmp_path, FACT)
    assert dbt(tmp_path, "build", "--full-refresh").returncode == 0
    assert len(incremental) == 160 and incremental == query(tmp_path, FACT)


def test_snapshot_keeps_the_old_name(tmp_path):
    build(tmp_path / "raw")
    env = {
        **os.environ,
        "PULSE_RAW": str(tmp_path / "raw"),
        "PULSE_DB": str(tmp_path / "test.duckdb"),
        "DBT_PROFILES_DIR": str(ROOT),
        "DBT_TARGET_PATH": str(tmp_path / "target"),
        "DBT_LOG_PATH": str(tmp_path / "logs"),
    }
    for _ in range(2):  # the second run must change nothing
        subprocess.run([sys.executable, "snapshot_history.py"], cwd=ROOT, env=env, check=True)
        rows = query(
            tmp_path,
            "select repo_name, dbt_valid_to is null from main_snapshots.snap_repos"
            " where repo_id = 1 order by dbt_valid_from",
        )
        assert rows == [("org/old-name", False), ("org/new-name", True)]


def test_slim_keeps_every_row_and_reads_nested_fields(tmp_path):
    assert build(tmp_path / "raw") == 160
    glob = (tmp_path / "raw" / "**" / "*.parquet").as_posix()
    rows = duckdb.sql(
        f"select event_type, min(item_number), max(item_number) from read_parquet('{glob}')"
        " group by 1 order by 1"
    ).fetchall()
    assert rows == [
        ("IssuesEvent", 3, 3),
        ("PullRequestEvent", 7, 7),
        ("PushEvent", None, None),
        ("WatchEvent", None, None),
    ]


@pytest.mark.parametrize("bad, code", [(False, 0), (True, 1)])
def test_dbt_build_passes_on_good_data_and_stops_on_bad(tmp_path, bad, code):
    build(tmp_path / "raw", bad)
    result = dbt(tmp_path, "build")
    assert result.returncode == code, result.stdout
    if bad:
        assert "source_not_null_github_archive_events_repo_id" in result.stdout
