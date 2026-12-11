"""Render a standalone HTML report without fetching external map data."""

import json
from html import escape


def clock(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def render_report(plan):
    routes = plan["routes"]
    start = min(route["stops"][0]["start_min"] for route in routes)
    finish = max(route["stops"][-1]["start_min"] for route in routes)
    span = max(finish - start, 1)
    rows = []
    gantt = []
    for route in routes:
        name = escape(route["name"])
        capacity = route["capacity"]
        utilization = f"{route['load'] / capacity:.1%}" if capacity else "—"
        rows.append(
            f"<h3>{name} <small>#{route['vehicle_id']}</small></h3>"
            f"<p>{route['distance_m'] / 1000:.2f} km / 走行 {route['driving_min']} 分"
            f" / 積載 {route['load']}/{capacity}（{utilization}）</p>"
            "<table><thead><tr><th>順</th><th>地点</th><th>到着</th><th>待機</th>"
            "<th>作業開始</th><th>作業終了</th><th>需要</th></tr></thead><tbody>"
        )
        bars = []
        for stop in route["stops"]:
            arrival, service, end = (stop[key] for key in ("arrival_min", "start_min", "end_min"))
            previous_end = route["stops"][stop["sequence"] - 1]["end_min"] if stop["sequence"] else arrival
            stop_name = escape(stop["name"])
            rows.append(
                f"<tr><td>{stop['sequence']}</td><td>{stop_name}</td><td>{clock(arrival)}</td>"
                f"<td>{stop['wait_min']} 分</td><td>{clock(service)}</td>"
                f"<td>{clock(end)}</td><td>{stop['demand']}</td></tr>"
            )
            for label, color, left, right in (
                ("走行", "drive", previous_end, arrival),
                ("待機", "wait", arrival, service),
                ("作業", "work", service, end),
            ):
                if right > left:
                    bars.append(
                        f'<span class="{color}" title="{stop_name} {label} {clock(left)}–{clock(right)}" '
                        f'style="left:{100 * (left - start) / span:.6f}%;width:{100 * (right - left) / span:.6f}%"></span>'
                    )
        rows.append("</tbody></table>")
        gantt.append(f'<div class="track-row"><div>{name} · #{route["vehicle_id"]}</div>'
                     f'<div class="track">{"".join(bars)}</div></div>')

    geometry = [
        {"id": route["vehicle_id"], "stops": [[stop["lon"], stop["lat"]] for stop in route["stops"]]}
        for route in routes
    ]
    road_map = any("road_segments" in route for route in plan["routes"])
    for entry, route in zip(geometry, plan["routes"], strict=True):
        entry["path"] = [point for leg in route["road_segments"] for point in leg] if "road_segments" in route else entry["stops"]
    map_description = (
        "指定された道路ネットワークに沿う経路です。" if road_map else "WGS 84 の地点を訪問順に直線で結んだ略図です。"
    )
    script_data = json.dumps(geometry, allow_nan=False).replace("<", r"\u003c")
    distance = sum(route["distance_m"] for route in routes) / 1000
    driving = sum(route["driving_min"] for route in routes)
    cost_summary = (
        f" · 車両費用合計 {plan['total_vehicle_cost']:,}" if "total_vehicle_cost" in plan else ""
    )
    return f"""<!doctype html>
<html lang="ja">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>配送計画</title>
<style>
:root {{font-family: system-ui,sans-serif; color:#172534; background:#eef3f6}}
body {{max-width:1100px;margin:0 auto;padding:2rem 1rem 4rem}}
h1 {{margin:0 0 .4rem;font-size:2.3rem}}
h2 {{margin:0 0 1rem}}
p {{line-height:1.5}}
section {{margin-top:1.3rem;padding:1.3rem;background:#fff;border:1px solid #cddae2;border-radius:12px;overflow:auto}}
canvas {{display:block;width:100%;height:auto;background:#edf5f5;border-radius:8px}}
table {{border-collapse:collapse;width:100%;min-width:36rem}}
td,th {{text-align:left;padding:.55rem;border-bottom:1px solid #e1e8eb}}
small {{color:#526677}}
.track-row {{display:grid;grid-template-columns:minmax(6rem,1fr) 4fr;gap:1rem;margin:.5rem 0;align-items:center}}
.track {{position:relative;height:1.7rem;background:#eaf0f3;border-radius:4px;overflow:hidden}}
.track span {{position:absolute;top:0;bottom:0}}
.scale {{display:flex;justify-content:space-between;color:#526677}}
.drive {{background:#126b8f}} .wait {{background:#edb545}} .work {{background:#228054}}
.legend {{display:inline-block;width:.9em;height:.9em;margin-right:.25rem;border-radius:2px}}
</style>
<main>
<h1>配送計画</h1>
<p>実行可能解 · 走行距離 {distance:.2f} km · 走行時間 {driving} 分{cost_summary}</p>
<section>
<h2>訪問順マップ</h2>
<p>{map_description}地点の数字は訪問順です。</p>
<label>車両 <select id="vehicle"><option value="">全車両</option></select></label>
<canvas id="map" width="1000" height="420" aria-label="配送経路の略図">訪問順は下の時刻表でも確認できます。</canvas>
</section>
<section>
<h2>ガントチャート</h2>
<p><span class="legend drive"></span>走行　<span class="legend wait"></span>待機　<span class="legend work"></span>作業</p>
<div class="track-row"><div></div><div class="scale"><span>{clock(start)}</span><span>{clock(finish)}</span></div></div>
{"".join(gantt)}
</section>
<section>
<h2>車両別配送スケジュール</h2>
{"".join(rows)}
</section>
</main>
<script>
const routes = {script_data};
const palette = ["#126b8f","#802971","#a64805","#16704e","#563da4"];
const selection = document.querySelector("#vehicle");
const canvas = document.querySelector("#map");
const context = canvas.getContext("2d");
const points = routes.flatMap(route => [...route.stops, ...route.path]);
const bounds = points.reduce(([west, east, south, north], [lon, lat]) =>
    [Math.min(west, lon), Math.max(east, lon), Math.min(south, lat), Math.max(north, lat)],
    [Infinity, -Infinity, Infinity, -Infinity]);
const [west, east, south, north] = bounds;
const correction = Math.max(.0001, Math.cos((south + north) * Math.PI / 360));
const scale = Math.min((canvas.width - 90) / Math.max((east - west) * correction, .00001),
                       (canvas.height - 90) / Math.max(north - south, .00001));
function project([lon, lat]) {{
    return [canvas.width / 2 + (lon - (west + east) / 2) * correction * scale,
            canvas.height / 2 - (lat - (south + north) / 2) * scale];
}}
function draw() {{
    context.clearRect(0, 0, canvas.width, canvas.height);
    routes.forEach((route, index) => {{
        if (selection.value && Number(selection.value) !== route.id) return;
        const positions = route.stops.map(project);
        const color = palette[index % palette.length];
        context.lineWidth = 3;
        context.strokeStyle = color;
        context.beginPath();
        route.path.map(project).forEach(([x, y], order) => order ? context.lineTo(x, y) : context.moveTo(x, y));
        context.stroke();
        const [firstLon, firstLat] = route.stops[0];
        const [lastLon, lastLat] = route.stops.at(-1);
        const returnsToStart = firstLon === lastLon && firstLat === lastLat;
        const markers = returnsToStart ? positions.slice(0, -1) : positions;
        markers.forEach(([x, y], order) => {{
            context.beginPath();
            context.fillStyle = color;
            context.arc(x, y, 10, 0, 2 * Math.PI);
            context.fill();
            context.fillStyle = "#fff";
            context.font = "bold 11px system-ui";
            context.textAlign = "center";
            context.textBaseline = "middle";
            context.fillText(String(order), x, y);
        }});
    }});
}}
routes.forEach((route) => selection.add(new Option("車両 #" + route.id, route.id)));
selection.addEventListener("change", draw);
draw();
</script>
</html>
"""
