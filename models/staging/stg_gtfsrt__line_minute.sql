select
    minute                              as minute_epoch,
    to_timestamp(minute)                as minute_utc,
    {{ local_time('minute') }}          as minute_local,
    route                               as route_id,
    n                                   as observations,
    avg                                 as avg_delay_s,
    med                                 as median_delay_s,
    p90                                 as p90_delay_s,
    max                                 as max_delay_s,
    late                                as late_observations,
    veh                                 as vehicles,
    res                                 as resolved_from_timetable
from {{ source('gtfsrt', 'line_minute') }}
