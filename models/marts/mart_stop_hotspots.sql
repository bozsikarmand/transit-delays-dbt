-- Stops that appear most often among a route's worst stops of the hour. Built
-- from the collector's hourly top-30 lists, so it ranks stops; it is not a full
-- per-stop delay total.
with agg as (
    select
        s.route_id,
        r.route_name,
        s.stop_id,
        st.stop_name,
        st.stop_lat,
        st.stop_lon,
        count(*)                                    as hours_in_top_list,
        sum(s.observations)                         as observations,
        sum(s.delay_sum_s)                          as delay_sum_s,
        sum(s.delay_sum_s) / sum(s.observations)    as avg_delay_s
    from {{ ref('int_route_hour_stops') }} s
    left join {{ ref('stg_gtfs__stops') }} st using (stop_id)
    left join {{ ref('dim_route') }} r using (route_id)
    group by all
)
select
    *,
    rank() over (partition by route_id order by delay_sum_s desc) as rank_in_route
from agg
