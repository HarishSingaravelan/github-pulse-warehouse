"""Daily pipeline: land one day of events, snapshot repo names, then build and test.

Settings come from the environment:
  PULSE_HOME       path to this repo
  PULSE_PYTHON     Python that has dbt installed (kept apart from Airflow's own packages)
  PULSE_TARGET     dev (DuckDB, the default) or snowflake, which adds a load step
  PULSE_ALERT_URL  optional webhook, for example Slack; failures are always logged
"""

import json
import logging
import os
import urllib.request
from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

HOME = os.environ.get("PULSE_HOME", "/opt/github-pulse-warehouse")
PYTHON = os.environ.get("PULSE_PYTHON", "python")


def alert(context) -> None:
    """Runs once a task has failed and has no retries left."""
    ti = context["task_instance"]
    text = f"{ti.dag_id}.{ti.task_id} failed for run {context['run_id']}"
    logging.getLogger("github_pulse").error("ALERT: %s", text)
    if url := os.environ.get("PULSE_ALERT_URL"):
        body = json.dumps({"text": text}).encode()
        req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10)


with DAG(
    dag_id="github_pulse",
    schedule="0 6 * * *",  # 06:00 UTC, when all of yesterday's files exist
    start_date=datetime(2026, 12, 19),
    catchup=False,
    max_active_runs=1,  # DuckDB allows one writer, and snapshots must run in date order
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
        "on_failure_callback": alert,
    },
) as dag:
    run = f'cd "{HOME}" && "{PYTHON}" tasks.py'
    # `day` can be passed in for a manual run or a backfill; otherwise it is yesterday.
    day = "{{ dag_run.conf.get('day') or macros.ds_add(dag_run.run_after | ds, -1) }}"

    ingest = BashOperator(task_id="ingest", bash_command=f"{run} ingest --start {day} --end {day}")
    snapshot = BashOperator(task_id="snapshot", bash_command=f"{run} history")
    # `dbt build` runs each model's tests right after it, and skips whatever depends on
    # a failure, so bad data stops here and does not reach the marts.
    build = BashOperator(task_id="build", bash_command=f"{run} build")

    if os.environ.get("PULSE_TARGET") == "snowflake":
        load = BashOperator(task_id="load", bash_command=f"{run} load")
        ingest >> load >> snapshot
    else:
        ingest >> snapshot
    snapshot >> build
