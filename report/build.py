"""Build a static, self-contained HTML report from the dbt marts.

No server and no CDN: the page holds inline SVG charts, a small hover script,
and a table view behind every chart. English and Hungarian, switchable.

Usage: uv run python report/build.py [--warehouse warehouse.duckdb] [--out report/out/index.html]
                                     [--synthetic | --source "BKK open data"]
"""

from __future__ import annotations

import argparse
import html
import json
import os
from datetime import date
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent

# Sequential blue ramp, steps 100..700 (light); dark mode runs it the other way,
# so values near zero recede into the surface in both modes.
RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

T = {
    "en": {
        "title": "Budapest public transport delays",
        "subtitle": "Built with dbt and DuckDB from the gtfsrt-delays collector's SQLite database.",
        "synthetic": "Synthetic sample data, generated for tests. These are not BKK measurements.",
        "period": "Period",
        "avg_delay": "Average delay",
        "late_share": "Late (≥ 5 min)",
        "observations": "Observations",
        "feed_ok": "Downloads without error",
        "last_day": "last full day",
        "daily_title": "Share of late observations per day",
        "daily_sub": "Network-wide; an observation is one vehicle's delay in one minute.",
        "how_title": "Typical delay by weekday and hour",
        "how_sub": "Network-wide average delay in seconds; the scale is below the chart.",
        "routes_title": "Routes with the highest share of late observations",
        "routes_sub": "Last 7 days, routes with at least 500 observations.",
        "stops_title": "Delay hotspots",
        "stops_sub": "Stops that most often rank among a route's worst stops of the hour.",
        "feeds_title": "Feed health, last 7 days",
        "table": "Table view",
        "date": "Date",
        "weekday": "Weekday",
        "hour": "Hour",
        "route": "Route",
        "mode": "Mode",
        "stop": "Stop",
        "hours": "Hours in top list",
        "feed": "Feed",
        "fetches": "Downloads",
        "ok": "OK",
        "dup": "Unchanged",
        "fail": "Failed",
        "p95": "p95 time (ms)",
        "sec": "s",
        "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "source": "Source",
        "footer": "Code: github.com/bozsikarmand/transit-delays-dbt",
    },
    "hu": {
        "title": "Budapesti közösségi közlekedés késései",
        "subtitle": "dbt-vel és DuckDB-vel készült a gtfsrt-delays gyűjtő SQLite-adatbázisából.",
        "synthetic": "Szintetikus mintaadat, tesztekhez generálva. Ezek nem BKK-mérések.",
        "period": "Időszak",
        "avg_delay": "Átlagos késés",
        "late_share": "Késő (≥ 5 perc)",
        "observations": "Megfigyelések",
        "feed_ok": "Hiba nélküli letöltés",
        "last_day": "utolsó teljes nap",
        "daily_title": "A késő megfigyelések aránya naponta",
        "daily_sub": "A teljes hálózatra; egy megfigyelés egy jármű késése egy percben.",
        "how_title": "Jellemző késés a hét napja és órája szerint",
        "how_sub": "A hálózat átlagos késése másodpercben; a skála a diagram alatt van.",
        "routes_title": "A legnagyobb késésaránnyal futó vonalak",
        "routes_sub": "Az utolsó 7 nap, legalább 500 megfigyeléssel.",
        "stops_title": "Késési gócpontok",
        "stops_sub": "Azok a megállók, amelyek a legtöbbször a vonal órás legrosszabb megállói közé kerültek.",
        "feeds_title": "A feedek állapota, utolsó 7 nap",
        "table": "Táblázatos nézet",
        "date": "Dátum",
        "weekday": "Nap",
        "hour": "Óra",
        "route": "Vonal",
        "mode": "Mód",
        "stop": "Megálló",
        "hours": "Órák a toplistán",
        "feed": "Feed",
        "fetches": "Letöltés",
        "ok": "Sikeres",
        "dup": "Változatlan",
        "fail": "Hibás",
        "p95": "p95 idő (ms)",
        "sec": "mp",
        "days": ["H", "K", "Sze", "Cs", "P", "Szo", "V"],
        "source": "Forrás",
        "footer": "Kód: github.com/bozsikarmand/transit-delays-dbt",
    },
}


def esc(x: object) -> str:
    return html.escape(str(x), quote=True)


def q(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def i18n(key: str) -> str:
    """A span that the language switch fills; English is the fallback text."""
    return f'<span data-i18n="{key}">{esc(T["en"][key])}</span>'


def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


# --- charts ---------------------------------------------------------------


def line_chart(rows: list[dict]) -> str:
    w, h, ml, mr, mt, mb = 760, 240, 48, 56, 12, 28
    pw, ph = w - ml - mr, h - mt - mb
    ys = [r["late_share"] for r in rows]
    ymax = max(0.05, max(ys) * 1.15)
    step = 0.05 if ymax > 0.15 else 0.02
    ticks = [i * step for i in range(int(ymax / step) + 1)]
    n = len(rows)

    def x(i: int) -> float:
        return ml + (pw * i / (n - 1) if n > 1 else pw / 2)

    def y(v: float) -> float:
        return mt + ph - ph * v / ymax

    grid = "".join(
        f'<line class="grid" x1="{ml}" x2="{ml + pw}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
        f'<text class="tick" x="{ml - 6}" y="{y(t) + 4:.1f}" text-anchor="end">{t * 100:.0f}%</text>'
        for t in ticks
    )
    path = " ".join(f"{'M' if i == 0 else 'L'}{x(i):.1f},{y(v):.1f}" for i, v in enumerate(ys))
    every = max(1, n // 6)
    xt = "".join(
        f'<text class="tick" x="{x(i):.1f}" y="{h - 8}" text-anchor="middle">{r["service_date_local"]:%m-%d}</text>'
        for i, r in enumerate(rows)
        if i % every == 0 or i == n - 1
    )
    hits = "".join(
        f'<rect class="hit" x="{x(i) - pw / max(n, 1) / 2:.1f}" y="{mt}" width="{pw / max(n, 1):.1f}" height="{ph}" '
        f'data-tip="{r["service_date_local"]}: {pct(r["late_share"])}" data-x="{x(i):.1f}" data-y="{y(r["late_share"]):.1f}"/>'
        for i, r in enumerate(rows)
    )
    last = rows[-1]
    end = (
        f'<circle class="dot" cx="{x(n - 1):.1f}" cy="{y(last["late_share"]):.1f}" r="4"/>'
        f'<text class="label" x="{x(n - 1) + 8:.1f}" y="{y(last["late_share"]) + 4:.1f}">{pct(last["late_share"])}</text>'
    )
    return (
        f'<svg viewBox="0 0 {w} {h}" role="img" class="chart line">{grid}'
        f'<line class="axis" x1="{ml}" x2="{ml + pw}" y1="{mt + ph}" y2="{mt + ph}"/>'
        f'<path class="series" d="{path}"/>{end}{xt}'
        f'<circle class="cursor" r="4" cx="-10" cy="-10"/>{hits}</svg>'
    )


def heatmap(rows: list[dict], days: list[str]) -> tuple[str, list[float]]:
    cell, gap, ml, mt = 26, 2, 40, 18
    vals = [r["avg_delay_s"] for r in rows]
    lo, hi = min(vals), max(vals)
    edges = [lo + (hi - lo) * i / len(RAMP) for i in range(len(RAMP) + 1)]

    def bucket(v: float) -> int:
        return min(len(RAMP) - 1, int((v - lo) / (hi - lo + 1e-9) * len(RAMP)))

    by = {(r["iso_weekday"], r["hour_of_day"]): r for r in rows}
    out = []
    for hr in range(0, 24, 3):
        out.append(f'<text class="tick" x="{ml + hr * cell + cell / 2}" y="{mt - 6}" text-anchor="middle">{hr}</text>')
    for d in range(1, 8):
        yy = mt + (d - 1) * cell
        out.append(
            f'<text class="tick" x="{ml - 6}" y="{yy + cell / 2 + 4}" text-anchor="end" data-day="{d - 1}">{days[d - 1]}</text>'
        )
        for hr in range(24):
            r = by.get((d, hr))
            if r is None:
                continue
            b = bucket(r["avg_delay_s"])
            out.append(
                f'<rect class="cell b{b}" x="{ml + hr * cell + gap / 2}" y="{yy + gap / 2}" '
                f'width="{cell - gap}" height="{cell - gap}" rx="2" '
                f'data-day="{d - 1}" data-hour="{hr}" data-v="{r["avg_delay_s"]:.0f}"/>'
            )
    w, h = ml + 24 * cell + 4, mt + 7 * cell + 4
    svg = f'<svg viewBox="0 0 {w} {h}" role="img" class="chart heat">{"".join(out)}</svg>'
    return svg, edges


def bars(rows: list[dict]) -> str:
    bh, gap, ml, mr = 20, 10, 64, 64
    w = 760
    pw = w - ml - mr
    vmax = max(r["late_share"] for r in rows) or 1
    out = []
    for i, r in enumerate(rows):
        y = i * (bh + gap)
        bw = max(2.0, pw * r["late_share"] / vmax)
        out.append(
            f'<text class="tick" x="{ml - 8}" y="{y + bh / 2 + 4}" text-anchor="end">{esc(r["route_name"])}</text>'
            f'<path class="bar" d="M{ml},{y} h{bw - 4:.1f} a4,4 0 0 1 4,4 v{bh - 8} a4,4 0 0 1 -4,4 h-{bw - 4:.1f} z" '
            f'data-tip="{esc(r["route_name"])} ({esc(r["mode"])}): {pct(r["late_share"])}, {r["avg_delay_s"]:.0f} s"/>'
            f'<text class="label" x="{ml + bw + 6:.1f}" y="{y + bh / 2 + 4}">{pct(r["late_share"])}</text>'
        )
    h = len(rows) * (bh + gap)
    return f'<svg viewBox="0 0 {w} {h}" role="img" class="chart bars">{"".join(out)}</svg>'


def table(headers: list[str], rows: list[list[object]], num: set[int]) -> str:
    th = "".join(f"<th{' class=num' if i in num else ''}>{h}</th>" for i, h in enumerate(headers))
    tr = "".join(
        "<tr>" + "".join(f"<td{' class=num' if i in num else ''}>{esc(c)}</td>" for i, c in enumerate(r)) + "</tr>" for r in rows
    )
    return f"<table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>"


def details(body: str) -> str:
    return f"<details><summary>{i18n('table')}</summary>{body}</details>"


# --- page -----------------------------------------------------------------

CSS = """
.viz-root{color-scheme:light;--surface:#fff;--page:#f9f9f9;--ink:#191919;--ink2:#666;--grid:#e7e7e7;--axis:#c2c2c2;
--series:#257de0;--ring:rgba(11,11,11,.10);--warn-bg:#fff4d6;--warn-ink:#6b4a00;
--b0:#cce3fd;--b1:#9dc8f7;--b2:#6aabf1;--b3:#338ced;--b4:#2370cd;--b5:#1757ac;--b6:#0e3d7e}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme=light])) .viz-root{color-scheme:dark;--surface:#191919;--page:#0b0b0b;
--ink:#efefef;--ink2:#9c9c9c;--grid:#303030;--axis:#474747;--series:#338ced;--ring:rgba(255,255,255,.10);--warn-bg:#3a2e10;--warn-ink:#ffd98a;
--b0:#0e3d7e;--b1:#1757ac;--b2:#2370cd;--b3:#338ced;--b4:#6aabf1;--b5:#9dc8f7;--b6:#cce3fd}}
*{box-sizing:border-box}body{margin:0}
.viz-root{background:var(--page);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;min-height:100vh}
main{max-width:860px;margin:0 auto;padding:24px 16px 48px}
header{display:flex;justify-content:space-between;gap:16px;align-items:flex-start}
h1{font-size:24px;margin:0 0 4px}h2{font-size:17px;margin:0}.sub{color:var(--ink2);margin:2px 0 12px;font-size:14px}
.lang button{font:inherit;font-size:13px;background:var(--surface);color:var(--ink);border:1px solid var(--axis);padding:3px 9px;cursor:pointer}
.lang button[aria-pressed=true]{background:var(--ink);color:var(--surface)}
.banner{background:var(--warn-bg);color:var(--warn-ink);padding:10px 14px;border-radius:6px;margin:16px 0;font-weight:600}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:16px 0}
.tile,.card{background:var(--surface);border:1px solid var(--ring);border-radius:8px;padding:14px 16px}
.tile .k{color:var(--ink2);font-size:13px}.tile .v{font-size:28px;font-weight:600}.tile .s{color:var(--ink2);font-size:12px}
.card{margin:16px 0}svg.chart{width:100%;height:auto;display:block;overflow:visible}
.grid{stroke:var(--grid);stroke-width:1}.axis{stroke:var(--axis);stroke-width:1}
.tick{fill:var(--ink2);font-size:11px;font-variant-numeric:tabular-nums}.label{fill:var(--ink);font-size:12px}
.series{fill:none;stroke:var(--series);stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.dot,.cursor{fill:var(--series);stroke:var(--surface);stroke-width:2}.cursor{visibility:hidden}.cursor.on{visibility:visible}.hit{fill:transparent}
.bar{fill:var(--series)}.bar:hover,.cell:hover{opacity:.8}
.cell.b0{fill:var(--b0)}.cell.b1{fill:var(--b1)}.cell.b2{fill:var(--b2)}.cell.b3{fill:var(--b3)}.cell.b4{fill:var(--b4)}.cell.b5{fill:var(--b5)}.cell.b6{fill:var(--b6)}
.legend{display:flex;gap:0;align-items:center;font-size:12px;color:var(--ink2);margin-top:8px;flex-wrap:wrap}
.legend span.sw{width:28px;height:10px;display:inline-block}.legend .lab{margin:0 8px}
details{margin-top:10px}summary{cursor:pointer;color:var(--ink2);font-size:13px}
table{border-collapse:collapse;width:100%;font-size:13px;margin-top:8px}th,td{text-align:left;padding:4px 8px;border-bottom:1px solid var(--grid)}
th{color:var(--ink2);font-weight:600}.num{text-align:right;font-variant-numeric:tabular-nums}
#tip{position:fixed;pointer-events:none;background:var(--ink);color:var(--surface);font-size:12px;padding:4px 8px;border-radius:4px;display:none;z-index:9}
footer{color:var(--ink2);font-size:12px;margin-top:24px}
"""

JS = """
const T = __T__;
const lang = (()=>{try{const s=localStorage.getItem('lang');if(s)return s}catch(e){}
  return (navigator.language||'en').toLowerCase().startsWith('hu')?'hu':'en'})();
const d = T[lang]||T.en;
document.documentElement.lang = lang;
document.title = d.title;
document.querySelectorAll('[data-i18n]').forEach(el=>{el.textContent=d[el.dataset.i18n]});
document.querySelectorAll('[data-day]').forEach(el=>{if(el.tagName==='text')el.textContent=d.days[+el.dataset.day]});
document.querySelectorAll('.lang button').forEach(b=>{b.setAttribute('aria-pressed',b.dataset.lang===lang);
  b.onclick=()=>{try{localStorage.setItem('lang',b.dataset.lang)}catch(e){};location.reload()}});
const tip=document.getElementById('tip');
function show(e,text){tip.textContent=text;tip.style.display='block';tip.style.left=(e.clientX+12)+'px';tip.style.top=(e.clientY+12)+'px'}
function hide(){tip.style.display='none'}
document.querySelectorAll('.cell').forEach(c=>{c.onmousemove=e=>show(e,`${d.days[+c.dataset.day]} ${c.dataset.hour}:00 – ${c.dataset.v} ${d.sec}`);c.onmouseleave=hide});
document.querySelectorAll('.bar').forEach(c=>{c.onmousemove=e=>show(e,c.dataset.tip);c.onmouseleave=hide});
document.querySelectorAll('svg.line').forEach(svg=>{const cur=svg.querySelector('.cursor');
  svg.querySelectorAll('.hit').forEach(h=>{h.onmousemove=e=>{cur.setAttribute('cx',h.dataset.x);cur.setAttribute('cy',h.dataset.y);cur.classList.add('on');show(e,h.dataset.tip)};
  h.onmouseleave=()=>{cur.classList.remove('on');hide()}})});
"""


def build(wh: Path, out: Path, synthetic: bool, source: str) -> None:
    con = duckdb.connect(str(wh), read_only=True)
    daily = q(con, "select * from mart_network_daily order by service_date_local")
    # the last day may still be running: tiles use the last day with 18+ hours
    full = [r for r in daily if r["hours_with_data"] >= 18] or daily
    last = full[-1]
    feeds = q(
        con,
        """select feed, sum(fetches) fetches, sum(ok) ok, sum(duplicates) dup, sum(failures) fail,
                             max(p95_duration_ms) p95
                      from mart_feed_health_daily
                      where service_date_local > (select max(service_date_local) - 7 from mart_feed_health_daily)
                      group by feed order by feed""",
    )
    feed_ok = sum(f["ok"] + f["dup"] for f in feeds) / max(1, sum(f["fetches"] for f in feeds))
    how = q(con, "select * from mart_network_hour_of_week order by iso_weekday, hour_of_day")
    routes = q(
        con,
        """select route_name, mode, sum(observations) obs,
                              sum(avg_delay_s * observations) / sum(observations) avg_delay_s,
                              sum(late_share * observations) / sum(observations) late_share
                       from mart_route_daily
                       where service_date_local > (select max(service_date_local) - 7 from mart_route_daily)
                       group by all having sum(observations) >= 500
                       order by late_share desc limit 15""",
    )
    stops = q(
        con,
        """select route_name, coalesce(stop_name, stop_id) stop, hours_in_top_list, avg_delay_s
                      from mart_stop_hotspots order by hours_in_top_list desc, delay_sum_s desc limit 10""",
    )
    con.close()

    heat_svg, edges = heatmap(how, T["en"]["days"])
    legend = "".join(f'<span class="sw" style="background:var(--b{i})"></span>' for i in range(len(RAMP)))
    legend = (
        f'<div class="legend"><span class="lab">{edges[0]:.0f} s</span>{legend}<span class="lab">{edges[-1]:.0f} s</span></div>'
    )
    period = f"{daily[0]['service_date_local']} – {daily[-1]['service_date_local']}"

    tiles = "".join(
        f'<div class="tile"><div class="k">{i18n(k)}</div><div class="v">{v}</div><div class="s">{s}</div></div>'
        for k, v, s in [
            ("avg_delay", f"{last['avg_delay_s']:.0f} s", f"{last['service_date_local']}, {i18n('last_day')}"),
            ("late_share", pct(last["late_share"]), f"{last['service_date_local']}, {i18n('last_day')}"),
            ("observations", f"{last['observations']:,}".replace(",", " "), f"{last['service_date_local']}"),
            ("feed_ok", pct(feed_ok), "7 d"),
        ]
    )
    banner = f'<div class="banner">{i18n("synthetic")}</div>' if synthetic else ""
    body = f"""
<div class="viz-root"><main>
<header><div><h1>{i18n("title")}</h1><p class="sub">{i18n("subtitle")}</p>
<p class="sub">{i18n("period")}: {esc(period)} · {i18n("source")}: {esc(source)}</p></div>
<div class="lang" role="group" aria-label="Language"><button data-lang="en">EN</button><button data-lang="hu">HU</button></div></header>
{banner}
<div class="tiles">{tiles}</div>
<section class="card"><h2>{i18n("daily_title")}</h2><p class="sub">{i18n("daily_sub")}</p>{line_chart(daily)}
{
        details(
            table(
                [i18n("date"), i18n("late_share"), i18n("avg_delay"), i18n("observations")],
                [[r["service_date_local"], pct(r["late_share"]), f"{r['avg_delay_s']:.0f}", r["observations"]] for r in daily],
                {1, 2, 3},
            )
        )
    }</section>
<section class="card"><h2>{i18n("how_title")}</h2><p class="sub">{i18n("how_sub")}</p>{heat_svg}{legend}
{
        details(
            table(
                [i18n("weekday"), i18n("hour"), i18n("avg_delay"), i18n("late_share")],
                [
                    [T["en"]["days"][r["iso_weekday"] - 1], r["hour_of_day"], f"{r['avg_delay_s']:.0f}", pct(r["late_share"])]
                    for r in how
                ],
                {1, 2, 3},
            )
        )
    }</section>
<section class="card"><h2>{i18n("routes_title")}</h2><p class="sub">{i18n("routes_sub")}</p>{bars(routes) if routes else ""}
{
        details(
            table(
                [i18n("route"), i18n("mode"), i18n("late_share"), i18n("avg_delay"), i18n("observations")],
                [[r["route_name"], r["mode"], pct(r["late_share"]), f"{r['avg_delay_s']:.0f}", r["obs"]] for r in routes],
                {2, 3, 4},
            )
        )
    }</section>
<section class="card"><h2>{i18n("stops_title")}</h2><p class="sub">{i18n("stops_sub")}</p>
{
        table(
            [i18n("route"), i18n("stop"), i18n("hours"), i18n("avg_delay")],
            [[r["route_name"], r["stop"], r["hours_in_top_list"], f"{r['avg_delay_s']:.0f}"] for r in stops],
            {2, 3},
        )
    }</section>
<section class="card"><h2>{i18n("feeds_title")}</h2>
{
        table(
            [i18n("feed"), i18n("fetches"), i18n("ok"), i18n("dup"), i18n("fail"), i18n("p95")],
            [[f["feed"], f["fetches"], f["ok"], f["dup"], f["fail"], f"{f['p95']:.0f}"] for f in feeds],
            {1, 2, 3, 4, 5},
        )
    }</section>
<footer>{i18n("footer")} · {date.today()}</footer>
</main><div id="tip"></div></div>"""
    page = (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{esc(T['en']['title'])}</title><style>{CSS}</style></head><body>{body}"
        f"<script>{JS.replace('__T__', json.dumps(T, ensure_ascii=False))}</script></body></html>"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"{out} ({len(page) // 1024} KiB)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--warehouse", default=os.environ.get("DBT_DUCKDB_PATH", str(ROOT / "warehouse.duckdb")))
    ap.add_argument("--out", default=str(ROOT / "report/out/index.html"))
    ap.add_argument("--synthetic", action="store_true", help="mark the page as synthetic sample data")
    ap.add_argument("--source", default="BKK open data (CC BY 4.0), collected with gtfsrt-delays")
    a = ap.parse_args()
    source = "scripts/make_sample.py" if a.synthetic else a.source
    build(Path(a.warehouse), Path(a.out), a.synthetic, source)


if __name__ == "__main__":
    main()
