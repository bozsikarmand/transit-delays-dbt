select
    id                                  as fetch_id,
    to_timestamp(fetched_at)            as fetched_at_utc,
    {{ local_time('fetched_at') }}      as fetched_at_local,
    feed,
    status                              as http_status,
    to_timestamp(feed_ts)               as feed_timestamp_utc,
    fetched_at - feed_ts                as feed_age_s,
    bytes,
    outcome,
    error,
    duration_ms
from {{ source('gtfsrt', 'fetch_log') }}
