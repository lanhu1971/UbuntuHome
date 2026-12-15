"""Extend a startup scenario without mutating its vehicles, stops or network."""

from ..delivery.delivery_plan import with_road_network
from ..road_network.matrix import road_point
from .conditions import apply_conditions


def available_points(scenario, network, *, include_used=False):
    if not network or not network.get("coordinates"):
        return {}
    occupied = {n["road_node_id"] for n in scenario["nodes"]}
    connected = {edge[key] for edge in network["edges"] for key in ("from", "to")}
    return {key: road_point(point) for key, point in network["coordinates"].items()
            if key in connected and (include_used or key not in occupied)}


def valid_name(value):
    return (isinstance(value, str) and 0 < len(value) <= 80 and value == value.strip()
            and all(c.isprintable() or c == "　" for c in value))


def expand(scenario, points, additions):
    if not isinstance(additions, list) or len(additions) > 100:
        raise ValueError("Invalid additions")
    nodes = list(scenario["nodes"])
    vehicles = list(scenario["vehicles"])
    depots = list(scenario.get("depot_ids", [1]))
    used = set()
    next_node = max(n["id"] for n in nodes) + 1
    next_vehicle = max(v["id"] for v in vehicles) + 1
    for item in additions:
        if not isinstance(item, dict) or not valid_name(item.get("name")):
            raise ValueError("Invalid name")
        name = item["name"]
        kind = item.get("kind")
        if kind == "vehicle" and item.keys() == {"kind", "name"}:
            if any(v["name"] == name for v in vehicles):
                raise ValueError("Duplicate vehicle name")
            # Editable fields are validated and replaced by apply_conditions.
            vehicles.append(dict(id=next_vehicle, name=name, capacity=0, fixed_cost=0,
                                 cost_per_driving_minute=0, start_depot_id=depots[0],
                                 end_depot_id=depots[0]))
            next_vehicle += 1
            continue
        if (kind not in ("depot", "stop")
                or item.keys() != {"kind", "name", "road", "start", "end"}):
            raise ValueError("Invalid location")
        road, start, end = item["road"], item["start"], item["end"]
        if (not isinstance(road, str) or road not in points or road in used
                or any(n["name"] == name for n in nodes)
                or type(start) is not int or type(end) is not int or not 0 <= start <= end <= 1440):
            raise ValueError("Invalid location or time window")
        used.add(road)
        lon, lat = points[road]
        if kind == "depot":
            depots.append(next_node)
        nodes.append(dict(id=next_node, name=name, road_node_id=road, lon=lon, lat=lat,
                          demand=0, service_time=0, tw_start=start, tw_end=end))
        next_node += 1
    data = scenario | {"nodes": nodes, "depot_ids": depots, "vehicles": vehicles}
    return data, bool(used)


def prepare_run(scenario, geometry, network, points, request):
    if not isinstance(request, dict):
        raise ValueError("Expected a JSON object")
    edits = request.copy()
    additions = edits.pop("additions", [])
    if not isinstance(additions, list):
        raise ValueError("Invalid additions")
    original_count = len(scenario["nodes"])
    scenario, rebuild = expand(scenario, points, additions)
    changes = edits.pop("locations", [])
    if not isinstance(changes, list):
        raise ValueError("Invalid locations")
    nodes = {n["id"]: n.copy() for n in scenario["nodes"]}
    seen = set()
    moved = set()
    for change in changes:
        if not isinstance(change, dict) or change.keys() != {"id", "address", "road"}:
            raise ValueError("Invalid location fields")
        key, address, road = change["id"], change["address"], change["road"]
        if type(key) is not int or key not in nodes or key in seen:
            raise ValueError("Invalid location ID")
        seen.add(key)
        if (not isinstance(address, str) or len(address) > 240
                or any(not c.isprintable() and c != "　" for c in address)):
            raise ValueError("Invalid address")
        node = nodes[key]
        node["address"] = address.strip()
        if road != node.get("road_node_id"):
            if not isinstance(road, str) or road not in points:
                raise ValueError("Unknown road point")
            node["road_node_id"] = road
            node["lon"], node["lat"] = points[road]
            moved.add(key)
    scenario = scenario | {"nodes": list(nodes.values())}
    if rebuild or moved:
        occupied = set()
        for i, node in enumerate(nodes.values()):
            if i < original_count and node["id"] not in moved:
                occupied.add(node["road_node_id"])
        for i, node in enumerate(nodes.values()):
            if i >= original_count or node["id"] in moved:
                if node["road_node_id"] in occupied:
                    raise ValueError("Occupied road point")
                occupied.add(node["road_node_id"])
        if "_input_arcs" in scenario:
            scenario["forbidden_arcs"] = scenario["_input_arcs"]
        scenario, geometry = with_road_network(scenario, network, include_geometry=True)
    data, roads, form = apply_conditions(scenario, edits, geometry)
    form.update(points=points, additions=additions)
    return data, roads, form
