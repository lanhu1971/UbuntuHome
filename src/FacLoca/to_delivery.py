"""Turn single-echelon facility allocations into independent per-depot VRPTW inputs."""

import argparse
import json
import tempfile
from pathlib import Path

from ..delivery.delivery_plan import matrix, validate_input
from ..Vrp.solve_vrptw import DEPOT_CLOSE, DEPOT_OPEN
from .export_allocations import position
from .facility_location import index_records, solve_facility_location


def delivery_inputs(scenario, result, routing):
    if result["status"] not in ("OPTIMAL", "FEASIBLE"):
        raise ValueError(f"Cannot create delivery inputs from status {result['status']}")
    if routing["input_source"] != "independent":
        raise ValueError("Delivery matrices must be independently supplied")
    facilities = index_records(scenario["facilities"], "facilities")
    customers = index_records(scenario["customers"], "customers")
    if facilities.keys() & customers.keys():
        raise ValueError("Facility and customer IDs must be distinct for the delivery matrix")
    order = routing["node_order"]
    if not isinstance(order, list) or len(set(order)) != len(order):
        raise ValueError("node_order must be an array of unique facility and customer IDs")
    indices = {identifier: i for i, identifier in enumerate(order)}
    distances = matrix(routing, "distance_m", len(order))
    durations = matrix(routing, "duration_s", len(order))

    by_site = {site["facility_id"]: [] for site in result["facilities"]}
    assigned = set()
    for row in result["assignments"]:
        customer = row["customer_id"]
        if customer in assigned:
            raise ValueError(f"Customer assigned more than once: {customer}")
        if row["demand"] != customers[customer]["demand"]:
            raise ValueError(f"Allocation and scenario demand differ: {customer}")
        assigned.add(customer)
        by_site[row["facility_id"]].append(customer)
    if assigned != customers.keys():
        raise ValueError("Every customer must be assigned")

    inputs = {}
    for site, allocated in by_site.items():
        if not allocated:
            continue
        lon, lat = position(facilities[site])
        nodes = [dict(id=1, name=site, lon=lon, lat=lat, demand=0, service_time=0,
                      tw_start=DEPOT_OPEN, tw_end=DEPOT_CLOSE)]
        for number, key in enumerate(allocated, 2):
            lon, lat = position(customers[key])
            schedule = routing["customers"][key]
            nodes.append(dict(id=number, name=key, lon=lon, lat=lat,
                              demand=customers[key]["demand"], service_time=schedule["service_time"],
                              tw_start=schedule["tw_start"], tw_end=schedule["tw_end"]))
        vehicles = [
            dict(id=number, name=row["name"], capacity=row["capacity"], start_depot_id=1, end_depot_id=1)
            for number, row in enumerate(routing["vehicles_by_facility"][site], 1)
        ]
        subset = [indices[key] for key in (site, *allocated)]
        data = {
            "input_source": "independent",
            "nodes": nodes,
            "vehicles": vehicles,
            "distance_m": [[distances[i][j] for j in subset] for i in subset],
            "duration_s": [[durations[i][j] for j in subset] for i in subset],
        }
        validate_input(data)
        inputs[site] = data
    return inputs


def export_inputs(inputs, destination, status):
    if destination.exists() or destination.is_symlink() or not destination.parent.is_dir():
        raise ValueError("Select a new output directory under an existing directory")
    with tempfile.TemporaryDirectory(prefix=".scm-delivery-inputs-", dir=destination.parent) as staging:
        output = Path(staging) / "output"
        output.mkdir()
        exports = []
        for number, (site, data) in enumerate(inputs.items(), 1):
            filename = f"depot-{number}.json"
            (output / filename).write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
            )
            exports.append({"facility_id": site, "scenario_file": filename})
        manifest = {"facility_status": status, "delivery_scenarios": exports}
        (output / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )
        output.rename(destination)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("routing_data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mode", choices=("p-median", "capacitated"), default="capacitated")
    args = parser.parse_args()
    try:
        scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
        routing = json.loads(args.routing_data.read_text(encoding="utf-8"))
        result = solve_facility_location(scenario, args.mode)
        inputs = delivery_inputs(scenario, result, routing)
        manifest = export_inputs(inputs, args.output, result["status"])
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    for entry in manifest["delivery_scenarios"]:
        print(f"{entry['facility_id']}: {args.output / entry['scenario_file']}")


if __name__ == "__main__":
    main()
