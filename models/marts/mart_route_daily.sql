-- Daily figures per route. Means and late shares are weighted by observations,
-- which makes them exact. Percentiles cannot be combined from hourly values, so
-- the day only reports the worst hourly p90 and the median of hourly medians.
select
    f.service_date_local,
    f.route_id,
    d.route_name,
    d.mode,
    count(*)                                                        as hours_with_data,
    sum(f.observations)                                             as observations,
    sum(f.avg_delay_s * f.observations) / sum(f.observations)      as avg_delay_s,
    sum(f.late_observations) / sum(f.observations)                 as late_share,
    median(f.median_delay_s)                                        as median_of_hourly_medians_s,
    max(f.p90_delay_s)                                              as worst_hourly_p90_s,
    max(f.max_delay_s)                                              as max_delay_s,
    sum(f.vehicle_minutes) / 60.0                                   as vehicle_hours,
    arg_max(f.hour_of_day, f.avg_delay_s)                           as worst_hour_of_day
from {{ ref('fct_route_hour') }} f
left join {{ ref('dim_route') }} d using (route_id)
group by all
