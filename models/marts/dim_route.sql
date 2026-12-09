-- Routes of the static GTFS, plus any route seen in the feeds but missing from it.
with seen as (
    select route_id, min(hour_local) as first_seen_local, max(hour_local) as last_seen_local
    from {{ ref('stg_gtfsrt__line_hour') }}
    group by route_id
),
routes as (
    select * from {{ ref('stg_gtfs__routes') }}
)
select
    coalesce(r.route_id, s.route_id)                as route_id,
    coalesce(r.route_short_name, s.route_id)        as route_name,
    r.route_long_name,
    coalesce(r.mode, 'unknown')                     as mode,
    r.route_color,
    s.first_seen_local,
    s.last_seen_local,
    r.route_id is not null                          as in_static_gtfs
from routes r
full outer join seen s on s.route_id = r.route_id
