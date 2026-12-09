-- Every minute row still held by the collector must be in the archive.
select s.minute_epoch, s.route_id
from {{ ref('stg_gtfsrt__line_minute') }} s
left join {{ ref('fct_route_minute') }} a using (minute_epoch, route_id)
where s.observations > 0 and a.route_id is null
