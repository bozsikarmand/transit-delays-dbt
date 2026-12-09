-- Typical delay by weekday and hour, per route: the shape of a normal week.
select
    f.route_id,
    d.route_name,
    f.iso_weekday,
    f.hour_of_day,
    count(*)                                                        as sample_hours,
    sum(f.observations)                                             as observations,
    sum(f.avg_delay_s * f.observations) / sum(f.observations)      as avg_delay_s,
    sum(f.late_observations) / sum(f.observations)                 as late_share,
    median(f.p90_delay_s)                                           as typical_p90_s
from {{ ref('fct_route_hour') }} f
left join {{ ref('dim_route') }} d using (route_id)
group by all
