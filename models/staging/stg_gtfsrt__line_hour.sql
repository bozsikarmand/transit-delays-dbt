select
    hour                                as hour_epoch,
    to_timestamp(hour)                  as hour_utc,
    {{ local_time('hour') }}            as hour_local,
    route                               as route_id,
    n                                   as observations,
    avg                                 as avg_delay_s,
    med                                 as median_delay_s,
    p90                                 as p90_delay_s,
    max                                 as max_delay_s,
    late                                as late_observations,
    res                                 as resolved_from_timetable,
    vehicle_minutes,
    stops                               as top_stops_json
from {{ source('gtfsrt', 'line_hour') }}
