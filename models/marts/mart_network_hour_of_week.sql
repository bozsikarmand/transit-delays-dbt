-- Network-wide typical delay by ISO weekday (1 = Monday) and hour of day.
select
    isodow(hour_local)                                              as iso_weekday,
    hour(hour_local)                                                as hour_of_day,
    count(*)                                                        as sample_hours,
    sum(observations)                                               as observations,
    sum(avg_delay_s * observations) / sum(observations)            as avg_delay_s,
    sum(late_observations) / sum(observations)                     as late_share
from {{ ref('stg_gtfsrt__network_hour') }}
where observations > 0
group by all
