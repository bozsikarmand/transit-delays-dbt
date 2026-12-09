{{ config(
    materialized='incremental',
    unique_key=['hour_epoch', 'route_id'],
    incremental_strategy='delete+insert',
    on_schema_change='fail'
) }}
-- One row per route and hour. Incremental: the collector rewrites the running
-- hour every 5 minutes, so each run reloads the last 3 hours it already has.
select
    h.hour_epoch,
    h.hour_utc,
    h.hour_local,
    cast(h.hour_local as date)                      as service_date_local,
    isodow(h.hour_local)                            as iso_weekday,
    hour(h.hour_local)                              as hour_of_day,
    isodow(h.hour_local) >= 6                       as is_weekend,
    h.route_id,
    h.observations,
    h.avg_delay_s,
    h.median_delay_s,
    h.p90_delay_s,
    h.max_delay_s,
    h.late_observations,
    h.late_observations / h.observations            as late_share,
    h.resolved_from_timetable,
    h.vehicle_minutes,
    h.vehicle_minutes / 60.0                        as avg_vehicles_in_service
from {{ ref('stg_gtfsrt__line_hour') }} h
where h.observations > 0
{% if is_incremental() %}
  and h.hour_epoch >= (select coalesce(max(hour_epoch), 0) - 3 * 3600 from {{ this }})
{% endif %}
