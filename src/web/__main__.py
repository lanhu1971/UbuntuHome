"""Serve two VRPTW plans on loopback or a selected private LAN, without a database."""

import argparse
import ipaddress
import json
import os
import secrets
import threading
from io import BytesIO
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..delivery.kml import write_kml
from .additions import available_points, prepare_run
from .conditions import conditions, select_network
from .facilities import alternatives
from ..FacLoca.scm_solver_examples import two_echelon_network
from ..delivery.delivery_plan import (
    NoPlanFound, build_plan, geojson_layers, route_vehicle_cost, with_road_network,
)


def demo_network():
    coordinates = {f"{x}-{y}": [135.46 + x * .006, 34.73 - y * .005]
                   for x in range(15) for y in range(9)}
    edges = []
    for origin in coordinates:
        x, y = map(int, origin.split("-"))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            dest = f"{x+dx}-{y+dy}"
            if dest in coordinates:
                edges.append({"from": origin, "to": dest, "distance_m": 550,
                              "duration_s": 120 if dx else 150})
    return dict(edges=edges, coordinates=coordinates)


def demo(*, extra_depots=False, network=None):
    # Synthetic street grid. Coordinates are illustrative, not actual roads.
    places = [
        (7, 4, "中央配送センター"), (2, 2, "西町店"), (4, 1, "北西倉庫"),
        (1, 5, "港北店"), (5, 6, "南市場"), (8, 1, "北町店"),
        (11, 2, "東物流センター"), (13, 4, "東口店"), (11, 7, "南東倉庫"),
        (7, 7, "南町店"), (3, 7, "西公園店"), (12, 1, "東北店"), (9, 5, "中央市場"),
    ]
    depot_ids = [1]
    if extra_depots:
        places.extend([(2, 4, "西配送センター"), (12, 5, "東配送センター")])
        depot_ids.extend([14, 15])
    if network is None:
        network = demo_network()
    coordinates = network["coordinates"]
    nodes = []
    for i, (x, y, name) in enumerate(places):
        key = f"{x}-{y}"
        lon, lat = coordinates[key]
        depot = i+1 in depot_ids
        nodes.append(dict(id=i+1, road_node_id=key, name=name, lon=lon, lat=lat,
                          demand=0 if depot else 2, service_time=0 if depot else 10,
                          tw_start=480, tw_end=1020 if depot else 780))
    vehicles = [dict(id=i, name=f"配送車 {i:02}", capacity=cap, fixed_cost=fixed,
                     cost_per_driving_minute=rate, start_depot_id=1, end_depot_id=1)
                for i, (cap, fixed, rate) in enumerate([(10, 3800, 60), (10, 4200, 45),
                                                       (10, 3600, 55), (14, 6900, 40)], 1)]
    return with_road_network(dict(nodes=nodes, vehicles=vehicles, depot_ids=depot_ids,
                                  input_source="independent"),
                             network, include_geometry=True)


def network_example(data=None):
    sample = data is None
    if sample:
        path = Path(__file__).resolve().parents[2] / "tests/fixtures/two_echelon_scenario.json"
        data = json.loads(path.read_text(encoding="utf-8"))
    return {"sample": sample, "input": data, "result": two_echelon_network(data)}


def recalculate_network(base, edits):
    """Only quantities may change. Preserve IDs, coordinates and all costs."""
    groups = ("factories", "distribution_centers", "customers")
    if not isinstance(edits, dict) or edits.keys() != set(groups):
        raise ValueError("Invalid groups")
    data = base.copy()
    for group in groups:
        rows = edits[group]
        if not isinstance(rows, list) or len(rows) != len(base[group]):
            raise ValueError("Invalid row count")
        data[group] = []
        fields = {"demand"} if group == "customers" else {"capacity", "fixed_shipment"}
        for source, row in zip(base[group], rows, strict=True):
            if not isinstance(row, dict) or row.keys() != fields:
                raise ValueError("Invalid fields")
            record = source.copy()
            for key, value in row.items():
                optional = key == "fixed_shipment" or (key == "capacity" and group == "distribution_centers")
                if optional and value is None:
                    record.pop(key, None)
                elif type(value) in (int, float) and 0 <= value <= 10**12:
                    record[key] = value
                else:
                    raise ValueError("Invalid quantity")
            data[group].append(record)
    return network_example(data)


def route_kml(plan, route):
    stream = BytesIO()
    subset = plan | {"routes": [route]}
    write_kml(stream, plan, *geojson_layers(subset))
    return stream.getvalue().decode("utf-8")


def dashboard(scenario, geometry=None, *, sample=False, facility=None, network_model=None, editor_data=None, results=None):
    vehicles = {v["id"]: v for v in scenario["vehicles"]}
    plans = []
    for objective in ("driving_time", "vehicle_cost"):
        plan = build_plan(scenario | {"objective": objective}, road_geometry=geometry)
        costs = [route_vehicle_cost(r, vehicles[r["vehicle_id"]])["total"] for r in plan["routes"]]
        plans.append({"plan": plan, "costs": costs,
                      "kml": [route_kml(plan, route) for route in plan["routes"]]})
    if results is None:
        results = {"facility": alternatives(facility), "networkModel": network_example(network_model)}
    payload = {"sample": sample, "plans": plans, **results,
               "conditions": editor_data}
    data = json.dumps(payload, ensure_ascii=False)
    template = Path(__file__).with_name("index.html").read_text(encoding="utf-8")
    module = Path(__file__).with_name("facility.js").read_text(encoding="utf-8")
    template = template.replace("__FACILITY_JS__", module)
    network_js = Path(__file__).with_name("network.js").read_text(encoding="utf-8")
    template = template.replace("__NETWORK_JS__", network_js)
    maps = Path(__file__).with_name("maps.js").read_text(encoding="utf-8")
    template = template.replace("__MAPS_JS__", maps)
    routes_js = Path(__file__).with_name("google_routes.js").read_text(encoding="utf-8")
    template = template.replace("__GOOGLE_ROUTES_JS__", routes_js)
    picker = Path(__file__).with_name("location_picker.js").read_text(encoding="utf-8")
    template = template.replace("__LOCATION_PICKER_JS__", picker)
    editor = Path(__file__).with_name("conditions.js").read_text(encoding="utf-8")
    template = template.replace("__CONDITIONS_JS__", editor)
    return template.replace("__SCM_DATA__", data.replace("<", r"\u003c")).encode()


def lan_interface(value):
    """Require an explicit host and prefix wholly inside one RFC 1918 network."""
    try:
        interface = ipaddress.IPv4Interface(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Expected IPv4 address/prefix") from error
    private = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    if ("/" not in value or not any(interface.network.subnet_of(ipaddress.IPv4Network(block))
                                    for block in private)
            or interface.ip in (interface.network.network_address, interface.network.broadcast_address)):
        raise argparse.ArgumentTypeError("Specify a private LAN host, e.g. 192.168.1.20/24")
    return interface


class ConsoleServer(ThreadingHTTPServer):
    def __init__(self, address, handler, interface=None):
        self.clients = interface.network if interface else ipaddress.IPv4Network("127.0.0.0/8")
        super().__init__(address, handler)

    def verify_request(self, request, client_address):
        return ipaddress.IPv4Address(client_address[0]) in self.clients


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path, help="Independent JSON scenario with vehicle costs")
    parser.add_argument("--road-network", type=Path)
    parser.add_argument("--facility", type=Path, help="Facility location scenario with coordinates")
    parser.add_argument("--two-echelon", type=Path, help="Factory, DC and customer scenario JSON")
    parser.add_argument("--lan", type=lan_interface, metavar="IP/PREFIX",
                        help="Bind to a private IPv4 address and accept only its subnet")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--html", type=Path, help="Write a standalone snapshot instead of serving")
    args = parser.parse_args()
    bind_ip = str(args.lan.ip) if args.lan else "127.0.0.1"
    if args.road_network and not args.scenario:
        parser.error("--road-network requires --scenario")
    network = None
    if args.scenario:
        scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
        geometry = None
        original_arcs = scenario.get("forbidden_arcs", [])
        if args.road_network:
            network = json.loads(args.road_network.read_text(encoding="utf-8"))
            scenario, geometry = with_road_network(scenario, network, include_geometry=True)
    else:
        network = demo_network()
        scenario, geometry = demo(extra_depots=not args.html, network=network)
    facility = json.loads(args.facility.read_text(encoding="utf-8")) if args.facility else None
    model = json.loads(args.two_echelon.read_text(encoding="utf-8")) if args.two_echelon else None
    results = {"facility": alternatives(facility), "networkModel": network_example(model)}

    def make_page(data, roads, editor_data):
        return dashboard(data, roads, sample=not args.scenario, results=results,
                         editor_data=editor_data)

    points = available_points(scenario, network, include_used=True) if not args.html else {}
    if args.road_network:
        scenario = scenario | {"_input_arcs": original_arcs}
    editor = conditions(scenario) | {"points": points, "additions": []} if not args.html else None
    if not args.scenario and editor:
        page = make_page(*select_network(scenario, geometry, set(), editor))
    else:
        page = make_page(scenario, geometry, editor)
    if args.html:
        with args.html.open("xb") as output:
            output.write(page)
        return

    leaflet = Path(__file__).with_name("vendor") / "leaflet"
    assets = {
        "/": ("text/html", page),
        "/leaflet.js": ("text/javascript", (leaflet / "leaflet.js").read_bytes()),
        "/leaflet.css": ("text/css", (leaflet / "leaflet.css").read_bytes()),
    }

    # A browser credential must be explicitly configured, separate from Routes.
    browser_key = "" if args.lan else os.getenv("GOOGLE_MAPS_BROWSER_KEY", "").strip()

    snapshots = {}
    solving = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def expected_host(self):
            return bind_ip if self.server.server_port == 80 else f"{bind_ip}:{self.server.server_port}"

        def do_POST(self):
            host = self.expected_host()
            if (self.path not in ("/solve", "/network/solve") or self.headers.get("Host") != host
                    or self.headers.get("Origin") != "http://" + host
                    or self.headers.get_content_type() != "application/json"):
                self.send_error(403)
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 1_000_000:
                    raise ValueError("Invalid size")
                request = json.loads(self.rfile.read(size))
            except (ValueError, RecursionError):
                self.send_error(400)
                return
            if not solving.acquire(blocking=False):
                self.send_error(409)
                return
            try:
                if self.path == "/network/solve":
                    outcome = recalculate_network(results["networkModel"]["input"], request)
                    response = {"input": outcome["input"], "result": outcome["result"]}
                else:
                    updated = prepare_run(scenario, geometry, network, points, request)
                    content = make_page(*updated)
                    path = "/?run=" + secrets.token_hex(12)
                    snapshots[path] = content
                    if len(snapshots) > 8:
                        del snapshots[next(iter(snapshots))]
                    response = {"path": path}
            except NoPlanFound:
                self.send_error(422)
                return
            except (ValueError, OverflowError):
                self.send_error(400)
                return
            finally:
                solving.release()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())

        def do_GET(self):
            if args.lan and self.headers.get("Host") != self.expected_host():
                self.send_error(403)
                return
            if self.path == "/maps-config":
                if (args.lan or self.headers.get("Host") != self.expected_host()
                        or self.headers.get("X-SCM-Map") != "browser"):
                    self.send_error(403)
                    return
                mime, content = "application/json", json.dumps({"key": browser_key}).encode()
            elif self.path.startswith("/?run="):
                mime, content = "text/html", snapshots.get(self.path)
                if content is None:
                    self.send_error(410, "Plan expired. Open / to start again.")
                    return
            elif self.path not in assets:
                self.send_error(404)
                return
            else:
                mime, content = assets[self.path]
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    with ConsoleServer((bind_ip, args.port), Handler, args.lan) as server:
        print(f"http://{bind_ip}:{server.server_port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
