-- Feed reliability per day: how often each download succeeded, came back
-- unchanged, or failed, and how slow and how old the feeds were.
select
    cast(fetched_at_local as date)                                  as service_date_local,
    feed,
    count(*)                                                        as fetches,
    count(*) filter (where outcome = 'ok')                          as ok,
    count(*) filter (where outcome = 'duplicate')                   as duplicates,
    count(*) filter (where outcome not in ('ok', 'duplicate'))      as failures,
    count(*) filter (where outcome = 'ok') / count(*)               as ok_share,
    quantile_cont(duration_ms, 0.5)                                 as median_duration_ms,
    quantile_cont(duration_ms, 0.95)                                as p95_duration_ms,
    quantile_cont(feed_age_s, 0.5) filter (where outcome = 'ok')    as median_feed_age_s
from {{ ref('stg_gtfsrt__fetch_log') }}
group by all
