"""Task runner (Windows has no make). Usage: python tasks.py <task> [extra args]"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
PY = sys.executable
DBT = [PY, "-c", "from dbt.cli.main import cli; cli()"]
FLUFF = [PY, "-m", "sqlfluff"]
TASKS = {
    "ingest": [[PY, "ingest/ingest.py"]],
    "load": [[PY, "load_snowflake.py"]],
    "history": [[PY, "snapshot_history.py"]],
    "build": [[*DBT, "build"]],
    "compare": [[PY, "compare_warehouses.py"]],
    "freshness": [[*DBT, "source", "freshness"]],
    "docs": [[*DBT, "docs", "generate"]],
    "test": [[PY, "-m", "pytest", "-q", "-n", "3"]],
    # The same SQL must be valid on both databases.
    "lint": [
        [PY, "-m", "ruff", "check", "."],
        [*FLUFF, "lint", "models", "tests"],
        [*FLUFF, "lint", "models", "tests", "--dialect", "snowflake"],
    ],
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in TASKS:
        sys.exit(f"Tasks: {', '.join(TASKS)}")
    (ROOT / "data").mkdir(exist_ok=True)
    env = {**os.environ, "DBT_PROFILES_DIR": str(ROOT), "PYTHONUTF8": "1"}
    if sys.argv[1] == "lint":
        env["PULSE_DB"] = ":memory:"  # DuckDB allows one writer; do not block a build
    codes = [subprocess.call(c + sys.argv[2:], cwd=ROOT, env=env) for c in TASKS[sys.argv[1]]]
    sys.exit(max(codes))
