"""Solve a single-echelon scenario and export QGIS-compatible allocation layers."""

import argparse
import json
import math
import tempfile
from pathlib import Path

from .facility_location import index_records, solve_facility_location


def position(record):
    coordinates = [record.get("lon"), record.get("lat")]
    for value, limit in zip(coordinates, (180, 90), strict=True):
        if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > limit:
            raise ValueError(f"{record['id']}: valid WGS 84 lon and lat are required")
    return coordinates


def feature(geometry_type, coordinates, properties):
    return {
        "type": "Feature",
        "geometry": {"type": geometry_type, "coordinates": coordinates},
        "properties": properties,
    }


def allocation_layers(scenario, result):
    if result["status"] not in ("OPTIMAL", "FEASIBLE"):
        raise ValueError(f"Cannot export a solution with status {result['status']}")
    facilities = index_records(scenario["facilities"], "facilities")
    customers = index_records(scenario["customers"], "customers")
    facility_positions = {key: position(record) for key, record in facilities.items()}
    customer_positions = {key: position(record) for key, record in customers.items()}
    open_facilities = {row["facility_id"]: row for row in result["facilities"]}
    allocations = {row["customer_id"]: row for row in result["assignments"]}

    sites = [
        feature("Point", location, {
            "facility_id": key, "opened": key in open_facilities,
            "assigned_demand": open_facilities.get(key, {}).get("assigned_demand", 0),
            "capacity": facilities[key].get("capacity"),
        })
        for key, location in facility_positions.items()
    ]
    demand_points = [
        feature("Point", location, allocations[key])
        for key, location in customer_positions.items()
    ]
    assignments = [
        feature("LineString", [facility_positions[row["facility_id"]], customer_positions[key]],
                row | {"geometry_source": "straight_allocation"})
        for key, row in allocations.items()
        if facility_positions[row["facility_id"]] != customer_positions[key]
    ]
    return {
        name: {"type": "FeatureCollection", "features": items}
        for name, items in (
            ("facilities.geojson", sites), ("customers.geojson", demand_points),
            ("allocations.geojson", assignments),
        )
    }


def export_layers(layers, destination):
    if destination.exists() or destination.is_symlink() or not destination.parent.is_dir():
        raise ValueError("Select a new output directory under an existing directory")
    with tempfile.TemporaryDirectory(prefix=".scm-allocation-", dir=destination.parent) as staging:
        directory = Path(staging) / "output"
        directory.mkdir()
        for name, collection in layers.items():
            (directory / name).write_text(
                json.dumps(collection, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                encoding="utf-8",
            )
        directory.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mode", choices=("p-median", "capacitated"), default="capacitated")
    parser.add_argument("--time-limit", type=float, default=10.0)
    args = parser.parse_args()
    try:
        scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
        result = solve_facility_location(scenario, args.mode, args.time_limit)
        export_layers(allocation_layers(scenario, result), args.output)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(f"{result['status']}: {args.output}")


if __name__ == "__main__":
    main()
