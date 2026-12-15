"""Extend a startup scenario without mutating its vehicles, stops or network."""

from ..delivery.delivery_plan import with_road_network
from ..road_network.matrix import road_point
from .conditions import apply_conditions


def available_points(scenario, network):
    if not network or not network.get("coordinates"):
        return {}
    occupied = {n["road_node_id"] for n in scenario["nodes"]}
    connected = {edge[key] for edge in network["edges"] for key in ("from", "to")}
    return {key: road_point(point) for key, point in network["coordinates"].items()
            if key in connected and key not in occupied}


def valid_name(value):
    return (isinstance(value, str) and 0 < len(value) <= 80 and value == value.strip()
            and all(c.isprintable() or c == "　" for c in value))


def expand(scenario, geometry, network, points, additions):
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
    if used:
        return with_road_network(data, network, include_geometry=True)
    return data, geometry


def prepare_run(scenario, geometry, network, points, request):
    if not isinstance(request, dict):
        raise ValueError("Expected a JSON object")
    edits = request.copy()
    additions = edits.pop("additions", [])
    if not isinstance(additions, list):
        raise ValueError("Invalid additions")
    if additions:
        scenario, geometry = expand(scenario, geometry, network, points, additions)
    data, roads, form = apply_conditions(scenario, edits, geometry)
    form.update(points=points, additions=additions)
    return data, roads, form
