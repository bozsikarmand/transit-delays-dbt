"""Write a synthetic gtfsrt-delays SQLite database for tests and development.

The tables and their invariants match what the collector writes
(github.com/bozsikarmand/gtfsrt-delays, internal/store/schema.sql):

- delays are in seconds; `late` counts observations of at least 300 s;
- a network hour is the union of that hour's route rows, so its n and late are
  sums and its max is the maximum over routes;
- minute rows exist only for the last 48 hours (the collector prunes older ones).

The values are made up: a weekday rush-hour profile per route plus noise. They
are not BKK data and must not be read as such. The route and stop IDs come from
the mini GTFS in sample/gtfs (BKK open data, CC BY 4.0).

Usage: python scripts/make_sample.py [out.db] [--days N] [--end YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
TZ = ZoneInfo("Europe/Budapest")
LATE = 300

# route_id -> (base delay s, rush-hour extra s, vehicles in service at peak)
PROFILE = {
    "1005": (40, 260, 6),  # bus 100E, airport
    "3010": (25, 110, 14),  # tram 1
    "3470": (20, 140, 10),  # tram 47
}


def routes() -> list[str]:
    with open(ROOT / "sample/gtfs/routes.txt", newline="", encoding="utf-8") as f:
        ids = [r["route_id"] for r in csv.DictReader(f)]
    return [r for r in ids if r in PROFILE] + [r for r in ids if r not in PROFILE]


def stop_ids() -> list[str]:
    with open(ROOT / "sample/gtfs/stops.txt", newline="", encoding="utf-8") as f:
        return [r["stop_id"] for r in csv.DictReader(f)]


def profile(route: str) -> tuple[int, int, int]:
    return PROFILE.get(route, (30, 120, 8))


def rush(local: datetime) -> float:
    """0..1 weight: peaks at 7:30 and 16:30 on weekdays, flat at weekends."""
    h = local.hour + local.minute / 60
    peak = math.exp(-((h - 7.5) ** 2) / 1.5) + math.exp(-((h - 16.5) ** 2) / 2.5)
    return min(peak, 1.0) * (0.35 if local.weekday() >= 5 else 1.0)


def service(local: datetime) -> float:
    """Share of the peak fleet in service: nothing between 0:00 and 4:30."""
    h = local.hour + local.minute / 60
    if h < 4.5:
        return 0.0
    return 0.45 + 0.55 * rush(local) if local.weekday() < 5 else 0.5


def delays(rng: random.Random, route: str, local: datetime, count: int) -> list[int]:
    base, extra, _ = profile(route)
    mean = base + extra * rush(local)
    out = []
    for _ in range(count):
        d = rng.gauss(mean, 45 + mean * 0.6)
        if rng.random() < 0.04:  # occasional disruption
            d += rng.uniform(300, 1200)
        out.append(int(max(-300, min(10800, d))))
    return out


def stats(ds: list[int]) -> dict:
    ds = sorted(ds)
    n = len(ds)
    return {
        "n": n,
        "avg": math.floor(sum(ds) / n + 0.5),
        "med": ds[n // 2],
        "p90": ds[math.floor(n * 0.9)],
        "max": ds[-1],
        "late": sum(1 for d in ds if d >= LATE),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default=str(ROOT / "sample/gtfsrt.db"))
    ap.add_argument("--days", type=int, default=21)
    ap.add_argument("--end", default="2026-12-09", help="last local day included")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    rng = random.Random(a.seed)
    out = Path(a.out)
    out.unlink(missing_ok=True)
    db = sqlite3.connect(out)
    db.executescript((ROOT / "sample/schema.sql").read_text(encoding="utf-8"))

    end_local = datetime.fromisoformat(a.end).replace(tzinfo=TZ) + timedelta(days=1)
    start_local = end_local - timedelta(days=a.days)
    start = int(start_local.timestamp())
    end = int(end_local.timestamp())
    minute_from = end - 48 * 3600
    rids, sids = routes(), stop_ids()

    fetch_id = 0
    for hour in range(start, end, 3600):
        hour_delays: dict[str, list[int]] = {}
        veh_min: dict[str, int] = {}
        minutes = 0
        for minute in range(hour, hour + 3600, 60):
            local = datetime.fromtimestamp(minute, TZ)
            # fetch log: three feeds per minute, a few failures and duplicates
            for feed in ("trip_updates", "vehicle_positions", "alerts"):
                fetch_id += 1
                r = rng.random()
                outcome, status = ("ok", 200)
                if r < 0.004:
                    outcome, status = ("error", 503)
                elif r < 0.02:
                    outcome = "duplicate"
                db.execute(
                    "INSERT INTO fetch_log VALUES (?,?,?,?,?,?,?,?,?)",
                    (
                        fetch_id,
                        minute,
                        feed,
                        status,
                        None if outcome == "error" else minute - rng.randint(5, 40),
                        None if outcome == "error" else rng.randint(200_000, 5_000_000),
                        outcome,
                        "HTTP 503" if outcome == "error" else None,
                        rng.randint(80, 900),
                    ),
                )
            share = service(local)
            if share == 0:
                continue
            minutes += 1
            for route in rids:
                veh = max(1, round(profile(route)[2] * share + rng.uniform(-1, 1)))
                ds = delays(rng, route, local, veh * 2)  # about two stops per vehicle
                hour_delays.setdefault(route, []).extend(ds)
                veh_min[route] = veh_min.get(route, 0) + veh
                if minute >= minute_from:
                    s = stats(ds)
                    db.execute(
                        "INSERT INTO line_minute VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (minute, route, s["n"], s["avg"], s["med"], s["p90"], s["max"], s["late"], veh, rng.randint(0, s["n"])),
                    )
        if not hour_delays:
            continue
        everything: list[int] = []
        for route, ds in hour_delays.items():
            everything.extend(ds)
            s = stats(ds)
            top = rng.sample(sids, 5)
            stops = [{"stop": sid, "sum": rng.randint(600, 30000), "n": rng.randint(3, 60)} for sid in top]
            stops.sort(key=lambda x: -x["sum"])
            db.execute(
                "INSERT INTO line_hour VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    hour,
                    route,
                    s["n"],
                    s["avg"],
                    s["med"],
                    s["p90"],
                    s["max"],
                    s["late"],
                    rng.randint(0, s["n"]),
                    veh_min[route],
                    json.dumps(stops),
                ),
            )
        s = stats(everything)
        db.execute(
            "INSERT INTO network_hour VALUES (?,?,?,?,?,?,?,?)",
            (hour, minutes, s["n"], s["avg"], s["med"], s["p90"], s["max"], s["late"]),
        )
    db.commit()
    counts = {
        t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t in ("fetch_log", "line_minute", "line_hour", "network_hour")
    }
    print(out, counts, datetime.now(UTC).isoformat(timespec="seconds"))


if __name__ == "__main__":
    main()
