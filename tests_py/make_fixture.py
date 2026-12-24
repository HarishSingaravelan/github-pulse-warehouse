"""Build a small made-up dataset, so CI needs no network and no real people's data.

It goes through the real slim() step, so CI covers ingestion as well as dbt.
--bad adds one event with no repo, to show the dbt tests catching it.
"""

import argparse
import gzip
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingest"))
from ingest import slim  # noqa: E402

TYPES = [
    ("PushEvent", {}),
    ("WatchEvent", {"action": "started"}),
    ("PullRequestEvent", {"action": "opened", "pull_request": {"number": 7}}),
    ("IssuesEvent", {"action": "closed", "issue": {"number": 3}}),
]


def event(n: int, day: str, hour: int, repo_name: str) -> dict:
    kind, payload = TYPES[n % len(TYPES)]
    return {
        "id": f"{day}-{hour}-{n}",
        "type": kind,
        "created_at": f"{day}T{hour:02d}:{n % 60:02d}:00Z",
        "actor": {"id": 100 + n % 5, "login": f"user{n % 5}"},
        "repo": {"id": 1 + n % 3, "name": repo_name if n % 3 == 0 else f"org/repo{n % 3}"},
        "payload": payload,
    }


def build(out: Path, bad: bool = False, skip: tuple = ()) -> int:
    """skip holds (day, hour) pairs to leave out, to imitate a late file."""
    rows = 0
    # Repo 1 is renamed between the two days.
    for day, name in [("2026-01-01", "org/old-name"), ("2026-01-02", "org/new-name")]:
        for hour in (0, 13):
            if (day, hour) in skip:
                continue
            events = [event(n, day, hour, name) for n in range(40)]
            if bad and day == "2026-01-02" and hour == 13:
                events[0]["repo"] = None
            with tempfile.TemporaryDirectory() as tmp:
                raw = Path(tmp) / "raw.json.gz"
                with gzip.open(raw, "wt", encoding="utf-8") as f:
                    f.writelines(json.dumps(e) + "\n" for e in events)
                target = out / f"event_date={day}" / f"hour_{hour:02d}.parquet"
                rows += slim(raw, target, f"{day}-{hour}.json.gz")
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--bad", action="store_true")
    a = p.parse_args()
    print(build(a.out, a.bad), "rows")
