"""Editable delivery fields. Routing data and identifiers stay server-side."""

from ..delivery.delivery_plan import NoPlanFound

NODE_FIELDS = ("demand", "service_time", "tw_start", "tw_end")
ENDPOINTS = ("start_depot_id", "end_depot_id")
VEHICLE_FIELDS = (*ENDPOINTS, "capacity", "fixed_cost", "cost_per_driving_minute")


def conditions(scenario):
    depots = set(scenario.get("depot_ids", [1]))
    paired = {}
    for pair in scenario.get("pickup_deliveries", []):
        a, b = pair["pickup_id"], pair["delivery_id"]
        paired[a], paired[b] = b, a
    def location(node):
        return {"address": node.get("address", ""), "road": node.get("road_node_id")}

    return {
        "depots": [{k: n[k] for k in ("id", "name", "tw_start", "tw_end")} | location(n)
                   for n in scenario["nodes"] if n["id"] in depots],
        "nodes": [{k: n[k] for k in ("name", "id", *NODE_FIELDS)}
                  | location(n) | {"paired": paired.get(n["id"]), "selected": True}
                  for n in scenario["nodes"] if n["id"] not in depots],
        "vehicles": [{k: v[k] for k in ("name", "id", *VEHICLE_FIELDS)}
                     for v in scenario["vehicles"]],
    }


def apply_conditions(scenario, edits, geometry=None):
    original = conditions(scenario)
    if not isinstance(edits, dict) or edits.keys() != {"nodes", "vehicles"}:
        raise ValueError("Invalid groups")
    candidates = {d["id"] for d in original["depots"]}
    updated = {}
    excluded = set()
    for group, fields in (("nodes", NODE_FIELDS), ("vehicles", VEHICLE_FIELDS)):
        rows = edits[group]
        if not isinstance(rows, list) or len(rows) != len(original[group]):
            raise ValueError("Invalid row count")
        changes = {}
        for row, source in zip(rows, original[group]):
            if not isinstance(row, dict):
                raise ValueError("Invalid row")
            row = row.copy()
            if group == "nodes":
                selected = row.pop("selected", None)
                if type(selected) is not bool:
                    raise ValueError("Invalid selection")
                source["selected"] = selected
                if not selected:
                    excluded.add(source["id"])
            if row.keys() != set(fields):
                raise ValueError("Invalid fields")
            for key, value in row.items():
                if key in ENDPOINTS:
                    if type(value) is not int or value not in candidates:
                        raise ValueError("Unknown depot")
                    continue
                limit = 1440 if key in ("tw_start", "tw_end", "service_time") else 10**9
                if type(value) is not int or not 0 <= value <= limit:
                    raise ValueError("Invalid number")
            if group == "nodes":
                if row["tw_start"] > row["tw_end"] or (source["paired"] is not None and row["demand"]):
                    raise ValueError("Invalid customer")
            source.update(row)
            changes[source["id"]] = row
        updated[group] = [item | changes.get(item["id"], {}) for item in scenario[group]]
    if len(excluded) == len(original["nodes"]):
        raise ValueError("Select a customer")
    if any(n["paired"] in excluded and n["selected"] for n in original["nodes"]):
        raise ValueError("Select both endpoints")
    return select_network(scenario | updated, geometry, excluded, original)


def select_network(scenario, geometry, excluded, editor):
    """Remove unused depots as well as deselected stops before routing."""
    depots = {v[key] for v in scenario["vehicles"] for key in ENDPOINTS}
    candidates = scenario.get("depot_ids", [1])
    excluded = excluded | (set(candidates) - depots)
    updated = {"depot_ids": [i for i in candidates if i in depots]}
    indices = [i for i, n in enumerate(scenario["nodes"]) if n["id"] not in excluded]
    remap = {old: new for new, old in enumerate(indices)}
    updated["nodes"] = [scenario["nodes"][i] for i in indices]
    updated["forbidden_arcs"] = [[remap[i], remap[j]] for i, j in scenario.get("forbidden_arcs", [])
                                 if i in remap and j in remap]
    updated["pickup_deliveries"] = [p for p in scenario.get("pickup_deliveries", [])
                                    if p["pickup_id"] not in excluded]

    def subset(matrix):
        return [[matrix[i][j] for j in indices] for i in indices]

    for field in ("distance_m", "duration_s"):
        updated[field] = subset(scenario[field])
    close = max(n["tw_end"] for n in updated["nodes"] if n["id"] in depots)
    if any(n["tw_start"] > close for n in updated["nodes"]):
        raise NoPlanFound("Time window after depot closing")
    return scenario | updated, subset(geometry) if geometry is not None else None, editor
