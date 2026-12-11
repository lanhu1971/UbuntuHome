"""Compare driving-time and vehicle-cost objectives on the same scenario."""

import argparse
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

from .delivery_plan import build_plan, route_vehicle_cost, validate_input


def compare_plans(scenario):
    cost_input = scenario | {"objective": "vehicle_cost"}
    _, vehicles, _, _ = validate_input(cost_input)
    by_vehicle_id = {vehicle["id"]: vehicle for vehicle in vehicles}
    plans = {
        objective: build_plan(scenario | {"objective": objective})
        for objective in ("driving_time", "vehicle_cost")
    }
    summaries = {}
    for objective, plan in plans.items():
        routes = plan["routes"]
        summaries[objective] = {
            "plan_id": plan["plan_id"],
            "solution_status": plan["solution_status"],
            "vehicles_serving_customers": [r["vehicle_id"] for r in routes if len(r["stops"]) > 2],
            "distance_m": sum(r["distance_m"] for r in routes),
            "driving_min": sum(r["driving_min"] for r in routes),
            "vehicle_cost": sum(route_vehicle_cost(r, by_vehicle_id[r["vehicle_id"]])["total"] for r in routes),
        }
    return {
        "plans": summaries,
        "vehicle_cost_minus_driving_time": {
            key: summaries["vehicle_cost"][key] - summaries["driving_time"][key]
            for key in ("distance_m", "driving_min", "vehicle_cost")
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    args = parser.parse_args()
    try:
        scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
        with redirect_stdout(sys.stderr):
            report = compare_plans(scenario)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
