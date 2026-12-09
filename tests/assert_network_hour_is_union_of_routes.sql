-- The collector computes a network hour from all observations of that hour, so
-- its count and late count are the sums over routes and its max the maximum.
with routes as (
    select hour_epoch,
           sum(observations) as n,
           sum(late_observations) as late,
           max(max_delay_s) as max_delay
    from {{ ref('stg_gtfsrt__line_hour') }}
    group by hour_epoch
)
select n.hour_epoch, n.observations, r.n, n.late_observations, r.late, n.max_delay_s, r.max_delay
from {{ ref('stg_gtfsrt__network_hour') }} n
left join routes r using (hour_epoch)
where r.hour_epoch is null
   or n.observations <> r.n
   or n.late_observations <> r.late
   or n.max_delay_s <> r.max_delay
