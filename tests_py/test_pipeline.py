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
