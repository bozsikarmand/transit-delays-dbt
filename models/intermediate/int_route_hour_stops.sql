-- One row per route, hour and stop from the collector's top-30 list. The list
-- only holds the worst stops of each hour, so sums over it are lower bounds.
with hours as (
    select hour_epoch, hour_local, route_id, top_stops_json
    from {{ ref('stg_gtfsrt__line_hour') }}
    where top_stops_json is not null
),
unnested as (
    select
        hour_epoch,
        hour_local,
        route_id,
        unnest(from_json(top_stops_json, '[{"stop":"VARCHAR","sum":"BIGINT","n":"INTEGER"}]')) as s
    from hours
)
select
    hour_epoch,
    hour_local,
    route_id,
    s.stop    as stop_id,
    s.sum     as delay_sum_s,
    s.n       as observations
from unnested
