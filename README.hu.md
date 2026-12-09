[English](README.md) · **Magyar**

# transit-delays-dbt

dbt-modellek, adattesztek és statikus riport a [gtfsrt-delays](https://github.com/bozsikarmand/gtfsrt-delays)
SQLite-adatbázisára. A gtfsrt-delays egy gyűjtő, amely a budapesti GTFS Realtime feedekből
percenkénti és óránkénti késésstatisztikát készít. A DuckDB csak olvasásra csatolja a gyűjtő
adatbázisát, így a gyűjtő zavartalanul fut tovább.

**Állapot:** 0.1.0-s verzió. A pipeline és a tesztjei a CI-ban szintetikus mintán futnak; a
riport valós adattal még nincs publikálva.

## Gyorsindítás

```bash
uv sync
uv run python scripts/make_sample.py        # szintetikus minta: sample/gtfsrt.db
uv run dbt build --profiles-dir .           # modellek, adattesztek, unit test
uv run python report/build.py --synthetic   # report/out/index.html
```

A minta kitalált adat a gyűjtő sémájával és invariánsaival (három hét, négy vonal). A riport
az oldalon szintetikusként jelöli.

Valós gyűjtőadatbázissal és a teljes statikus GTFS-sel:

```bash
GTFSRT_DB=/ut/gtfsrt.db GTFS_DIR=/ut/budapest_gtfs uv run dbt build --profiles-dir .
uv run python report/build.py
```

## Modellek

| Réteg | Modell | Tartalom |
|---|---|---|
| staging | `stg_gtfsrt__line_hour`, `__line_minute`, `__network_hour`, `__fetch_log` | a gyűjtő táblái átnevezve, UTC és helyi (Europe/Budapest) idővel |
| staging | `stg_gtfs__routes`, `stg_gtfs__stops` | a `routes.txt` és a `stops.txt` `read_csv`-vel; a vonaltípusok módokra képezve, a BKK bővített típusaival együtt |
| intermediate | `int_route_hour_stops` | az órás top-30 megállólisták JSON-ból kibontva |
| marts | `fct_route_hour` | vonalanként és óránként egy sor, **inkrementális** (az utolsó 3 órát újratölti, mert a gyűjtő 5 percenként újraírja a futó órát) |
| marts | `fct_route_minute` | a percsorok **inkrementális archívuma**; a gyűjtő ezeket 48 óra után törli |
| marts | `dim_route` | a statikus GTFS vonalai, plusz a csak a feedekben látott vonalak |
| marts | `mart_route_daily`, `mart_network_daily` | napi adatok vonalanként és a teljes hálózatra |
| marts | `mart_route_hour_of_week`, `mart_network_hour_of_week` | jellemző késés a hét napja és órája szerint |
| marts | `mart_stop_hotspots` | megállók rangsora aszerint, hányszor kerültek a vonal órás legrosszabb megállói közé |
| marts | `mart_feed_health_daily` | letöltési eredmények, időtartam és feedkor feedenként és naponta |

### Összesítési szabályok

- Az átlagok és a késésarányok a megfigyelések számával súlyozottak, így a napi értékek
  pontosak. Ezt egy unit test ellenőrzi: 10 megfigyelés 60 s-os és 30 megfigyelés 300 s-os
  átlaggal együtt 240 s, nem 180 s.
- Medián és percentilis órás értékekből nem számolható össze. A napi martok csak a
  legrosszabb órás p90-et és az órás mediánok mediánját adják meg, ezt az oszlopnevek is
  jelzik.
- A gócpont-mart a gyűjtő top-30 listáiból készül, ezért megállókat rangsorol; nem
  megállónkénti teljes késésösszeg.

## Tesztek

A `dbt build` 37 tesztet futtat (36 adattesztet és egy unit testet):

- not null, unique és relationship tesztek, elfogadott feednevek és értéktartományok,
  például 0 ≤ késésarány ≤ 1, valamint késés a gyűjtő −300 és 10 800 s közötti ablakán belül;
- a gyűjtő invariánsai: késő ≤ n, medián ≤ p90 ≤ max, és minden hálózati óra a vonalsorai
  uniója (az n és a késő összeg, a max a maximum);
- az, hogy a percarchívum a forrás minden még meglévő percsorát tartalmazza;
- egy dbt unit test a súlyozott napi átlagra.

A `scripts/check_incremental.py` a minta egy másolatából épít, újrafuttat (a sorszám nem
változhat), majd a gyűjtő törléséhez hasonlóan az utolsó óra kivételével törli a forrás
percsorait, és ellenőrzi, hogy az archívum megtartja őket.

A generikus tesztek (`unique_combination`, `value_between`, `expression_true`) a
`tests/generic` alatt vannak, így a projektnek nem kell dbt-csomag.

## Riport

A `report/build.py` egyetlen önálló HTML-fájlt ír, szerver és CDN nélkül:

- fő számok az utolsó teljes napra;
- a késő megfigyelések napi aránya;
- hét napja × óra hőtérkép;
- az utolsó 7 nap legnagyobb késésarányú vonalai;
- késési gócpontok és a feedek állapota.

Minden diagramnak van hover-tooltipje és táblázatos nézete. Az oldal követi a rendszer világos
vagy sötét módját, és angol/magyar nyelvváltója van.

## Napi futtatás

A `dbt build` naponta legalább egyszer fusson, hogy a `fct_route_minute` átmásolja a percsorokat,
mielőtt a gyűjtő törli őket. Például cronból:

```
15 4 * * *  cd /opt/transit-delays-dbt && GTFSRT_DB=/var/lib/gtfsrt/gtfsrt.db uv run dbt build --profiles-dir . && uv run python report/build.py
```

A DuckDB csak olvasásra nyitja meg az SQLite-fájlt, így a gyűjtő futás közben is írhat.

## Felépítés

```
models/            staging-, intermediate- és mart-modellek a YAML-leírásaikkal
tests/             egyedi tesztek; tests/generic: a generikus tesztek
macros/            local_time()
scripts/           make_sample.py (szintetikus adat), check_incremental.py
report/build.py    statikus HTML-riport
sample/            a gyűjtő sémája és egy mini GTFS (négy vonal)
```

## Adatok és licenc

Kód: MIT. A `sample/gtfs` mini GTFS-e a BKK nyílt adata,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). A mintaadatbázis generált, mérést
nem tartalmaz.
