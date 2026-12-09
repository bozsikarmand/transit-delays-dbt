with src as (
    select * from read_csv('{{ var("gtfs_dir") }}/stops.txt', header = true, all_varchar = true)
)
select
    stop_id,
    stop_name,
    cast(stop_lat as double) as stop_lat,
    cast(stop_lon as double) as stop_lon
from src
