"""Land GitHub Archive hours as slim Parquet files.

python ingest/ingest.py --start 2026-12-19 --end 2026-12-22 --hours 0 6 12 18

Each raw hour goes to a temporary file, is cut down to the columns we model, and
is then deleted, so the raw JSON never builds up on disk. Hours that are already
landed are skipped, which makes a re-run safe.
"""

import argparse
import sys
import tempfile
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import duckdb

URL = "https://data.gharchive.org/{day}-{hour}.json.gz"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw" / "events"

SLIM = """
copy (
    select
        id as event_id,
        type as event_type,
        timezone('UTC', created_at) as created_at,  -- plain UTC timestamp
        (actor ->> 'id')::bigint as actor_id,
        actor ->> 'login' as actor_login,
        (repo ->> 'id')::bigint as repo_id,
        repo ->> 'name' as repo_name,
        (org ->> 'id')::bigint as org_id,
        org ->> 'login' as org_login,
        payload ->> 'action' as action,
        coalesce(
            payload ->> '$.pull_request.number', payload ->> '$.issue.number'
        )::bigint as item_number,
        $source as source_file,
        timezone('UTC', now()) as loaded_at
    from read_json(
        $path,
        format = 'newline_delimited',
        columns = {
            id: 'VARCHAR', type: 'VARCHAR', created_at: 'TIMESTAMPTZ',
            actor: 'JSON', repo: 'JSON', org: 'JSON', payload: 'JSON'
        }
    )
) to '__OUT__' (format parquet, compression zstd)
"""


def slim(raw: Path, out: Path, source: str) -> int:
    """Convert one raw file. Written under a temporary name, then renamed, so a
    crash can never leave a half-written file that looks landed."""
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part")
    with duckdb.connect() as con:
        con.execute("set timezone = 'UTC'")
        sql = SLIM.replace("__OUT__", part.as_posix().replace("'", "''"))
        con.execute(sql, {"path": raw.as_posix(), "source": source})
        rows = con.execute("select count(*) from read_parquet(?)", [part.as_posix()]).fetchone()[0]
    part.replace(out)
    return rows


def land(day: date, hour: int) -> str:
    out = RAW / f"event_date={day}" / f"hour_{hour:02d}.parquet"
    if out.exists():
        return f"{day} {hour:02d}h  already landed"
    url = URL.format(day=day, hour=hour)
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw.json.gz"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (batch download)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw.write_bytes(r.read())
        rows = slim(raw, out, url.rsplit("/", 1)[1])
        return f"{day} {hour:02d}h  {rows:>7,} rows  {raw.stat().st_size / 1e6:.1f} MB raw"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--start", type=date.fromisoformat, required=True)
    p.add_argument("--end", type=date.fromisoformat, required=True)
    p.add_argument("--hours", type=int, nargs="+", default=[0, 6, 12, 18])
    a = p.parse_args()
    days = [a.start + timedelta(d) for d in range((a.end - a.start).days + 1)]
    failed = 0
    with ThreadPoolExecutor(3) as pool:
        jobs = [(d, h, pool.submit(land, d, h)) for d in days for h in a.hours]
        for d, h, job in jobs:
            try:
                print(job.result())
            except (urllib.error.URLError, TimeoutError) as e:
                failed += 1
                print(f"{d} {h:02d}h  FAILED: {e}")
    if failed:
        sys.exit(f"{failed} hour(s) failed; run again to retry only those")


if __name__ == "__main__":
    main()
