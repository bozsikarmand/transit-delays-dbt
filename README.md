**English** · [Magyar](README.hu.md)

# transit-delays-dbt

dbt models, data tests and a static report over the SQLite database of
[gtfsrt-delays](https://github.com/bozsikarmand/gtfsrt-delays), a collector that turns the
Budapest GTFS Realtime feeds into per-minute and per-hour delay statistics.
DuckDB attaches the collector's database read-only, so the collector keeps running untouched.

**Status:** version 0.1.0. The pipeline and its tests run on a synthetic sample in CI; the
report has not been published with real data yet.

## Quick start

```bash
uv sync
uv run python scripts/make_sample.py        # synthetic sample: sample/gtfsrt.db
uv run dbt build --profiles-dir .           # models, data tests, unit test
uv run python report/build.py --synthetic   # report/out/index.html
```

The sample is made-up data with the collector's schema and invariants (three weeks, four
routes). The report marks it as synthetic on the page.

With a real collector database and the full static GTFS:

```bash
GTFSRT_DB=/path/to/gtfsrt.db GTFS_DIR=/path/to/budapest_gtfs uv run dbt build --profiles-dir .
uv run python report/build.py
```

## Models

| Layer | Model | What it holds |
|---|---|---|
| staging | `stg_gtfsrt__line_hour`, `__line_minute`, `__network_hour`, `__fetch_log` | the collector's tables renamed, with UTC and local (Europe/Budapest) times |
| staging | `stg_gtfs__routes`, `stg_gtfs__stops` | `routes.txt` and `stops.txt` read with `read_csv`; route types mapped to modes, BKK's extended types included |
| intermediate | `int_route_hour_stops` | the hourly top-30 stop lists unnested from JSON |
| marts | `fct_route_hour` | one row per route and hour, **incremental** (reloads the last 3 hours, because the collector rewrites the running hour every 5 minutes) |
| marts | `fct_route_minute` | **incremental archive** of the minute rows, which the collector deletes after 48 hours |
| marts | `dim_route` | routes of the static GTFS plus routes seen only in the feeds |
| marts | `mart_route_daily`, `mart_network_daily` | daily figures per route and for the network |
| marts | `mart_route_hour_of_week`, `mart_network_hour_of_week` | typical delay by weekday and hour |
| marts | `mart_stop_hotspots` | stops ranked by how often they are among a route's worst stops of the hour |
| marts | `mart_feed_health_daily` | download outcomes, duration and feed age per feed and day |

### Aggregation rules

- Means and late shares are weighted by the number of observations, so daily values are
  exact. A unit test checks this: 10 observations averaging 60 s and 30 averaging 300 s give
  240 s, not 180 s.
- Medians and percentiles cannot be combined from hourly values. The daily marts only give
  the worst hourly p90 and the median of the hourly medians, under names that say so.
- The hotspot mart is built from the collector's top-30 lists, so it ranks stops; it is not a
  total delay per stop.

## Tests

`dbt build` runs 37 tests (36 data tests and a unit test):

- not-null, unique and relationship tests, accepted feed names, and value ranges, for example
  0 ≤ late share ≤ 1 and delays inside the collector's −300 to 10 800 s window;
- the collector's invariants: late ≤ n, median ≤ p90 ≤ max, and every network hour equal to
  the union of its route rows (n and late are sums, max is the maximum);
- that the minute archive covers every minute row still in the source;
- a dbt unit test of the weighted daily mean.

`scripts/check_incremental.py` builds from a copy of the sample, reruns (the counts must not
change), then deletes all but the last hour of minute rows from the source, as the
collector's pruning would, and checks that the archive keeps them.

The generic tests (`unique_combination`, `value_between`, `expression_true`) live in
`tests/generic`, so the project needs no dbt packages.

## Report

`report/build.py` writes one self-contained HTML file with no server and no CDN:

- headline figures for the last full day;
- the daily share of late observations;
- a weekday × hour heatmap;
- the routes with the highest late share over the last 7 days;
- delay hotspots and feed health.

Every chart has a hover tooltip and a table view. The page follows the system's light or dark
mode and has an English/Hungarian switch.

## Running it daily

Run `dbt build` at least once a day, so that `fct_route_minute` copies the minute rows before
the collector prunes them. For example, from cron:

```
15 4 * * *  cd /opt/transit-delays-dbt && GTFSRT_DB=/var/lib/gtfsrt/gtfsrt.db uv run dbt build --profiles-dir . && uv run python report/build.py
```

DuckDB opens the SQLite file read-only, so the collector can keep writing during the run.

## Layout

```
models/            staging, intermediate and mart models, with their YAML
tests/             singular tests; tests/generic: the generic tests
macros/            local_time()
scripts/           make_sample.py (synthetic data), check_incremental.py
report/build.py    static HTML report
sample/            the collector's schema and a mini GTFS (four routes)
```

## Data and licence

Code: MIT. The mini GTFS in `sample/gtfs` is BKK open data,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The sample database is generated
and contains no measurements.
