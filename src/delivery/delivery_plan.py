"""Create, store and export a VRPTW plan from independently supplied matrices."""

import argparse
import json
import math
import tempfile
import sys
from pathlib import Path
from uuid import UUID, uuid5

from sqlalchemy import text

# VS Code's Run Python File starts this file outside its package.
if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "src.delivery"

from .delivery_report import render_report
from .kml import write_kml
from ..integrations.google_matrix import get_engine
from ..road_network.matrix import build_matrix
from ..Vrp.solve_vrptw import DEPOT_CLOSE, DEPOT_OPEN, shipment_load_changes, solve_vrptw


PLAN_NAMESPACE = UUID("5bd85efd-6db7-4fd7-951a-6cf9198eeb35")


def integer(value, label, *, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label}: expected an integer >= {minimum}")
    return value


def matrix(data, key, size):
    rows = data[key]
    if not isinstance(rows, list) or len(rows) != size:
        raise ValueError(f"{key}: expected {size} rows")
    for i, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != size:
            raise ValueError(f"{key}: expected {size} columns in row {i}")
        for j, value in enumerate(row):
            integer(value, f"{key}[{i}][{j}]")
        if row[i] != 0:
            raise ValueError(f"{key}: diagonal must be zero")
    return rows


def unique_ids(items, label):
    ids = [integer(item["id"], f"{label}.id", minimum=1) for item in items]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{label}: duplicate IDs")
    if any(not isinstance(item["name"], str) or not item["name"].strip() for item in items):
        raise ValueError(f"{label}: names must be nonempty strings")


def validate_input(data):
    if data["input_source"] != "independent":
        raise ValueError("Use independent matrices with permission to store and display them")
    nodes, vehicles = data["nodes"], data["vehicles"]
    if len(nodes) < 2 or not vehicles:
        raise ValueError("A depot, at least one customer and at least one vehicle are required")
    unique_ids(nodes, "nodes")
    unique_ids(vehicles, "vehicles")
    for node in nodes:
        for key, limit in (("lon", 180), ("lat", 90)):
            value = node[key]
            if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > limit:
                raise ValueError(f"{key}: invalid WGS 84 coordinate")
        for key in ("demand", "service_time", "tw_start", "tw_end"):
            integer(node[key], key)
        if not node["tw_start"] <= node["tw_end"] <= 1440:
            raise ValueError("Invalid time window")
    depot_ids = data.get("depot_ids")
    if depot_ids is None:
        depot = nodes[0]
        if depot["id"] != 1 or (depot["tw_start"], depot["tw_end"]) != (DEPOT_OPEN, DEPOT_CLOSE):
            raise ValueError("Node zero must be depot ID 1 with time window 08:00–17:00")
        depots = {1}
    else:
        if not isinstance(depot_ids, list) or not depot_ids:
            raise ValueError("depot_ids must be a nonempty array")
        depots = {integer(value, "depot_ids", minimum=1) for value in depot_ids}
        if len(depots) != len(depot_ids) or not depots.issubset({node["id"] for node in nodes}):
            raise ValueError("depot_ids must be distinct IDs from nodes")
        if len(depots) == len(nodes):
            raise ValueError("At least one customer is required")
    for node in nodes:
        if node["id"] in depots and (node["demand"] or node["service_time"]):
            raise ValueError("Depots must have zero demand and service time")
    pairs = data.get("pickup_deliveries", [])
    if not isinstance(pairs, list):
        raise ValueError("pickup_deliveries must be an array")
    by_id = {node["id"]: node for node in nodes}
    paired_ids = set()
    for pair in pairs:
        integer(pair["quantity"], "quantity", minimum=1)
        for key in ("pickup_id", "delivery_id"):
            endpoint = integer(pair[key], key, minimum=1)
            if endpoint not in by_id or endpoint in depots or endpoint in paired_ids:
                raise ValueError("Pickup and delivery endpoints must be distinct, unrepeated customer IDs")
            if by_id[endpoint]["demand"]:
                raise ValueError("Pickup and delivery endpoint demand must be zero; use pair quantity")
            paired_ids.add(endpoint)
    vehicle_ids = {vehicle["id"] for vehicle in vehicles}
    for node in nodes:
        if "allowed_vehicle_ids" not in node:
            continue
        allowed = node["allowed_vehicle_ids"]
        if node["id"] in depots or not isinstance(allowed, list) or not allowed:
            raise ValueError("allowed_vehicle_ids must be a nonempty array on a customer")
        ids = {integer(value, "allowed_vehicle_ids", minimum=1) for value in allowed}
        if len(ids) != len(allowed) or not ids.issubset(vehicle_ids):
            raise ValueError("allowed_vehicle_ids must be distinct IDs from vehicles")
    objective = data.get("objective", "driving_time")
    if objective not in ("driving_time", "vehicle_cost"):
        raise ValueError("objective must be driving_time or vehicle_cost")
    endpoints = set()
    for vehicle in vehicles:
        integer(vehicle["capacity"], "capacity")
        if objective == "vehicle_cost":
            integer(vehicle["fixed_cost"], "fixed_cost")
            integer(vehicle["cost_per_driving_minute"], "cost_per_driving_minute")
        if "shift" in vehicle:
            shift = vehicle["shift"]
            if not isinstance(shift, list) or len(shift) != 2:
                raise ValueError("Vehicle shift must contain a start and an end")
            start, end = (integer(value, "shift") for value in shift)
            if not start <= end <= 1440:
                raise ValueError("Invalid vehicle shift")
        endpoints.add(integer(vehicle["start_depot_id"], "start_depot_id", minimum=1))
        endpoints.add(integer(vehicle["end_depot_id"], "end_depot_id", minimum=1))
    if endpoints != depots:
        raise ValueError("Vehicle endpoints must reference the declared depots and use each depot")
    forbidden = data.get("forbidden_arcs", [])
    if not isinstance(forbidden, list):
        raise ValueError("forbidden_arcs must be an array of node index pairs")
    for pair in forbidden:
        if (not isinstance(pair, list) or len(pair) != 2
                or any(type(i) is not int or not 0 <= i < len(nodes) for i in pair)
                or pair[0] == pair[1]):
            raise ValueError("Each forbidden arc must connect distinct zero-based node indices")
    distances = matrix(data, "distance_m", len(nodes))
    durations = matrix(data, "duration_s", len(nodes))
    if objective == "vehicle_cost":
        minute_bound = max(1440, (max(map(max, durations)) + 59) // 60)
        cost_bound = sum(
            vehicle["fixed_cost"] + minute_bound * vehicle["cost_per_driving_minute"]
            for vehicle in vehicles
        )
        if cost_bound >= 2**63 - 1:
            raise ValueError("Vehicle costs exceed the integer objective range")
    return nodes, vehicles, distances, durations


def route_vehicle_cost(route, vehicle):
    fixed = vehicle["fixed_cost"] if len(route["stops"]) > 2 else 0
    driving = route["driving_min"] * vehicle["cost_per_driving_minute"]
    return {"fixed": fixed, "driving": driving, "total": fixed + driving}


class NoPlanFound(ValueError):
    """The routing solver returned no schedule for this scenario."""


def build_plan(data, *, road_geometry=None):
    nodes, vehicles, distances, durations = validate_input(data)
    solver_vehicles = [vehicle | {"vehicle_name": vehicle["name"]} for vehicle in vehicles]
    minimize_cost = data.get("objective") == "vehicle_cost"
    pairs = data.get("pickup_deliveries", [])
    schedules = solve_vrptw(
        nodes, solver_vehicles, durations, capture_schedule=True, depot_ids=data.get("depot_ids"),
        minimize_vehicle_cost=minimize_cost, pickup_deliveries=pairs,
        forbidden_arcs=data.get("forbidden_arcs", ()),
    )
    if schedules is None:
        raise NoPlanFound("No feasible VRPTW solution found")

    routes = []
    changes = shipment_load_changes(nodes, pairs) if pairs else None
    for vehicle, schedule in zip(vehicles, schedules, strict=True):
        stops = []
        route_load = onboard = sum(nodes[index]["demand"] for index, _ in schedule)
        distance_m = driving_min = 0
        for sequence, (index, start_min) in enumerate(schedule):
            node = nodes[index]
            arrival_min = start_min
            if sequence:
                previous_index = schedule[sequence - 1][0]
                leg_min = (durations[previous_index][index] + 59) // 60
                arrival_min = stops[-1]["end_min"] + leg_min
                driving_min += leg_min
                distance_m += distances[previous_index][index]
            if arrival_min > start_min:
                raise ValueError("Inconsistent service start in solver result")
            stops.append({
                "sequence": sequence, "node_id": node["id"], "name": node["name"],
                "lon": node["lon"], "lat": node["lat"], "arrival_min": arrival_min,
                "start_min": start_min, "end_min": start_min + node["service_time"],
                "wait_min": start_min - arrival_min, "demand": node["demand"],
            })
            if changes is not None:
                onboard += changes[node["id"]]
                route_load = max(route_load, onboard)
                stops[-1]["load_after"] = onboard
        routes.append({
            "vehicle_id": vehicle["id"], "name": vehicle["name"], "capacity": vehicle["capacity"],
            "load": route_load, "distance_m": distance_m,
            "driving_min": driving_min, "stops": stops,
        })
        if road_geometry is not None:
            routes[-1]["road_segments"] = [
                road_geometry[origin][destination]
                for (origin, _), (destination, _) in zip(schedule, schedule[1:])
            ]
        if minimize_cost:
            routes[-1]["cost"] = route_vehicle_cost(routes[-1], vehicle)
    plan = {
        "schema_version": 1, "input_source": data["input_source"],
        "solution_status": "feasible", "routes": routes,
    }
    if pairs:
        plan["pickup_deliveries"] = pairs
    if minimize_cost:
        plan["objective"] = "vehicle_cost"
        plan["total_vehicle_cost"] = sum(route["cost"]["total"] for route in routes)
    if data.get("road_attribution"):
        plan["road_attribution"] = data["road_attribution"]
    content = json.dumps(plan, sort_keys=True, ensure_ascii=False)
    plan["plan_id"] = str(uuid5(PLAN_NAMESPACE, content))
    return plan


def store_plan(engine, plan):
    with engine.begin() as connection:
        connection.execute(text("""
            INSERT INTO public.delivery_plans (plan_id, plan)
            VALUES (:plan_id, CAST(:plan AS jsonb))
            ON CONFLICT (plan_id) DO NOTHING
        """), {"plan_id": UUID(plan["plan_id"]), "plan": json.dumps(plan, ensure_ascii=False)})
        if load_plan(connection, plan["plan_id"]) != plan:
            raise ValueError("Saved plan differs from the requested plan")


def load_plan(connection, plan_id):
    plan = connection.execute(text("""
        SELECT plan FROM public.delivery_plans WHERE plan_id = :plan_id
    """), {"plan_id": UUID(str(plan_id))}).scalar_one_or_none()
    if plan is None:
        raise ValueError("Plan ID was not found")
    return plan


def feature(kind, coordinates, attributes):
    return {"type": "Feature", "geometry": {"type": kind, "coordinates": coordinates},
            "properties": attributes}


def geojson_layers(plan):
    points, segments = [], []
    for route in plan["routes"]:
        attributes = {"vehicle_id": route["vehicle_id"], "vehicle": route["name"]}
        previous = None
        for order, stop in enumerate(route["stops"]):
            coordinate = [stop["lon"], stop["lat"]]
            properties = {key: value for key, value in stop.items() if key not in ("lon", "lat")}
            points.append(feature("Point", coordinate, attributes | properties))
            if previous is not None:
                road_segments = route.get("road_segments")
                points_on_leg = road_segments[order - 1] if road_segments is not None else [previous, coordinate]
                if len(points_on_leg) > 1 and any(point != points_on_leg[0] for point in points_on_leg[1:]):
                    segments.append(feature("LineString", points_on_leg, attributes | {
                        "from_sequence": stop["sequence"] - 1, "to_sequence": stop["sequence"],
                        "geometry_source": "road_network" if road_segments is not None else "straight_segment",
                    }))
            previous = coordinate
    return ({"type": "FeatureCollection", "features": items} for items in (points, segments))


def export_plan(plan, destination):
    if destination.exists():
        raise ValueError("Choose a new output directory")
    points, segments = geojson_layers(plan)
    with tempfile.TemporaryDirectory(prefix=".scm-plan-", dir=destination.parent) as staging:
        directory = Path(staging) / "plan"
        directory.mkdir()
        for name, value in (("plan.json", plan), ("stops.geojson", points), ("routes.geojson", segments)):
            (directory / name).write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (directory / "report.html").write_text(render_report(plan), encoding="utf-8")
        write_kml(directory / "delivery.kml", plan, points, segments)
        directory.rename(destination)


def road_geometry_from_paths(paths, coordinates):
    points = {}
    for row in paths:
        for path in row:
            for node_id in path or ():
                if node_id in points:
                    continue
                point = coordinates.get(node_id)
                if not isinstance(point, list) or len(point) != 2 or any(
                    type(value) not in (int, float) or not math.isfinite(value) or abs(value) > limit
                    for value, limit in zip(point, (180, 90), strict=True)
                ):
                    raise ValueError(f"Missing or invalid road coordinate for {node_id}")
                points[node_id] = point
    return [[[points[node_id] for node_id in path] if path is not None else None for path in row]
            for row in paths]


def with_road_network(scenario, network, *, include_geometry=False):
    stops = [node["road_node_id"] for node in scenario["nodes"]]
    coordinates = network.get("coordinates")
    include_paths = include_geometry and coordinates is not None
    if include_paths and not isinstance(coordinates, dict):
        raise ValueError("Road coordinates must map node IDs to longitude and latitude")
    result = build_matrix(network | {"stop_nodes": stops}, include_paths=include_paths)
    scenario = scenario | {
        key: [[0 if value is None else value for value in row] for row in result[key]]
        for key in ("distance_m", "duration_s")
    }
    if network.get("attribution"):
        scenario["road_attribution"] = network["attribution"]
    scenario["forbidden_arcs"] = scenario.get("forbidden_arcs", []) + result["unreachable_pairs"]
    if include_geometry:
        geometry = road_geometry_from_paths(result["paths"], coordinates) if include_paths else None
        return scenario, geometry
    return scenario


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    solve = commands.add_parser("solve", help="Solve a scenario and create report files")
    solve.add_argument("scenario", type=Path)
    solve.add_argument("output", type=Path)
    solve.add_argument("--road-network", type=Path, help="Build matrices from this directed road network")
    solve.add_argument("--save", action="store_true", help="Also save the result to PostgreSQL")
    export = commands.add_parser("export", help="Read a saved plan and create report files")
    export.add_argument("plan_id", type=UUID)
    export.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("Choose a new output directory inside an existing directory")
    engine = get_engine() if args.command == "export" or args.save else None
    try:
        if args.command == "solve":
            scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
            geometry = None
            if args.road_network is not None:
                network = json.loads(args.road_network.read_text(encoding="utf-8"))
                scenario, geometry = with_road_network(scenario, network, include_geometry=True)
            plan = build_plan(scenario, road_geometry=geometry)
            if engine is not None:
                store_plan(engine, plan)
                print(f"Saved plan {plan['plan_id']}")
        else:
            with engine.connect() as connection:
                plan = load_plan(connection, args.plan_id)
        export_plan(plan, args.output)
        print(f"Plan {plan['plan_id']}: {args.output}")
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.error(str(error))
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    main()
