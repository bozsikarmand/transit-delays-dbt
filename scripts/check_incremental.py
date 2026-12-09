"""Check the incremental models against a pruning collector.

1. Build everything from the sample database and count the fact rows.
2. Run again: the counts must not change (no duplicates from the lookback).
3. Delete all but the last hour of minute rows from a copy of the source, as
   the collector's 48-hour pruning would, and run again: the minute archive
   must keep every row.

Usage: uv run python scripts/check_incremental.py
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent


def dbt(*args: str, env: dict[str, str]) -> None:
    subprocess.run(["dbt", *args, "--profiles-dir", str(ROOT), "--quiet"], cwd=ROOT, env=env, check=True)


def counts(path: Path) -> tuple[int, int]:
    con = duckdb.connect(str(path), read_only=True)
    try:
        h = con.execute("select count(*) from fct_route_hour").fetchone()[0]
        m = con.execute("select count(*) from fct_route_minute").fetchone()[0]
    finally:
        con.close()
    return h, m


def main() -> int:
    src = ROOT / "sample/gtfsrt.db"
    if not src.exists():
        print("sample/gtfsrt.db missing: run scripts/make_sample.py first", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        source = tmp / "gtfsrt.db"
        shutil.copy(src, source)
        env = {**os.environ, "GTFSRT_DB": str(source), "DBT_DUCKDB_PATH": str(tmp / "wh.duckdb")}

        dbt("run", "--full-refresh", env=env)
        first = counts(tmp / "wh.duckdb")
        dbt("run", env=env)
        second = counts(tmp / "wh.duckdb")
        print(f"full refresh {first}, rerun {second}")
        if first != second:
            print("FAIL: rerun changed the fact row counts", file=sys.stderr)
            return 1

        db = sqlite3.connect(source)
        pruned = db.execute("delete from line_minute where minute < (select max(minute) from line_minute) - 3600").rowcount
        db.commit()
        db.close()
        dbt("run", "-s", "fct_route_minute", env=env)
        third = counts(tmp / "wh.duckdb")
        print(f"pruned {pruned} minute rows in the source, archive {third[1]}")
        if third[1] != first[1]:
            print("FAIL: the minute archive lost rows after source pruning", file=sys.stderr)
            return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
