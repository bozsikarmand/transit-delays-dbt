{{ config(
    materialized='incremental',
    unique_key=['minute_epoch', 'route_id'],
    incremental_strategy='delete+insert',
    on_schema_change='fail'
) }}
-- Archive of the per-minute rows. The collector deletes them after 48 hours;
-- running dbt at least once a day keeps the full history here.
select
    minute_epoch,
    minute_utc,
    minute_local,
    route_id,
    observations,
    avg_delay_s,
    median_delay_s,
    p90_delay_s,
    max_delay_s,
    late_observations,
    vehicles,
    resolved_from_timetable
from {{ ref('stg_gtfsrt__line_minute') }}
where observations > 0
{% if is_incremental() %}
  and minute_epoch > (select coalesce(max(minute_epoch), 0) - 600 from {{ this }})
{% endif %}
