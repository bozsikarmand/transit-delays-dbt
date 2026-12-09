-- Network-wide daily figures. Coverage is the share of minutes the collector
-- stored out of the minutes with service (it stores nothing when no vehicle runs).
select
    cast(hour_local as date)                                        as service_date_local,
    count(*)                                                        as hours_with_data,
    sum(minutes_collected)                                          as minutes_collected,
    sum(observations)                                               as observations,
    sum(avg_delay_s * observations) / sum(observations)            as avg_delay_s,
    sum(late_observations) / sum(observations)                     as late_share,
    max(p90_delay_s)                                                as worst_hourly_p90_s,
    max(max_delay_s)                                                as max_delay_s
from {{ ref('stg_gtfsrt__network_hour') }}
where observations > 0
group by all
