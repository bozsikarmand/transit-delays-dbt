-- Static GTFS routes.txt. route_type follows the GTFS reference plus the
-- extended types BKK uses (11 = trolleybus, 109 = suburban railway).
with src as (
    select * from read_csv('{{ var("gtfs_dir") }}/routes.txt', header = true, all_varchar = true)
)
select
    route_id,
    route_short_name,
    route_long_name,
    cast(route_type as integer) as route_type,
    case cast(route_type as integer)
        when 0 then 'tram'
        when 1 then 'metro'
        when 2 then 'rail'
        when 3 then 'bus'
        when 4 then 'ferry'
        when 11 then 'trolleybus'
        when 109 then 'suburban rail'
        else 'other'
    end as mode,
    route_color
from src
