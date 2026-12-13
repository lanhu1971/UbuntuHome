"""Compare objectives or road constraints on the same delivery scenario."""

import argparse
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

from .delivery_plan import NoPlanFound, build_plan, route_vehicle_cost, validate_input, with_road_network


def summarize(plan, by_vehicle_id):
    routes = plan["routes"]
    return {
        "plan_id": plan["plan_id"],
        "solution_status": plan["solution_status"],
        "vehicles_serving_customers": [r["vehicle_id"] for r in routes if len(r["stops"]) > 2],
        "distance_m": sum(r["distance_m"] for r in routes),
        "driving_min": sum(r["driving_min"] for r in routes),
        "vehicle_cost": sum(route_vehicle_cost(r, by_vehicle_id[r["vehicle_id"]])["total"] for r in routes),
    }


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
        summaries[objective] = summarize(plan, by_vehicle_id)
    return {
        "plans": summaries,
        "vehicle_cost_minus_driving_time": {
            key: summaries["vehicle_cost"][key] - summaries["driving_time"][key]
            for key in ("distance_m", "driving_min", "vehicle_cost")
        },
    }


def compare_road_constraints(scenario, network):
    """Vary only arrival side and immediate reversal, preserving explicit bans."""
    if not network.get("left_side_stops"):
        raise ValueError("Road comparison requires left_side_stops")
    if type(network.get("ban_u_turns", False)) is not bool:
        raise ValueError("ban_u_turns must be a boolean")
    summaries = {}
    for name, left, ban in (
        ("baseline", False, False), ("left_only", True, False),
        ("ban_only", False, True), ("both", True, True),
    ):
        variant = network | {"ban_u_turns": ban}
        if not left:
            variant.pop("left_side_stops")
        data = with_road_network(scenario, variant)
        _, vehicles, _, _ = validate_input(data | {"objective": "vehicle_cost"})
        try:
            plan = build_plan(data)
        except NoPlanFound:
            summaries[name] = {"solution_status": "no_solution_found"}
            continue
        summaries[name] = summarize(plan, {v["id"]: v for v in vehicles})

    baseline = summaries["baseline"]
    for summary in summaries.values():
        summary["delta_from_baseline"] = (
            {key: summary[key] - baseline[key]
             for key in ("distance_m", "driving_min", "vehicle_cost")}
            if "vehicle_cost" in baseline and "vehicle_cost" in summary else None
        )
    return {"objective": scenario.get("objective", "driving_time"), "plans": summaries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("--road-network", type=Path,
                        help="Compare left-side arrival and U-turn rules at a fixed objective")
    args = parser.parse_args()
    try:
        scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
        with redirect_stdout(sys.stderr):
            if args.road_network is None:
                report = compare_plans(scenario)
            else:
                network = json.loads(args.road_network.read_text(encoding="utf-8"))
                report = compare_road_constraints(scenario, network)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
