"""Compare a baseline and an alternative single-echelon facility scenario."""

import argparse
import json
from pathlib import Path

from .facility_location import index_records, solve_facility_location


def compare_scenarios(baseline, alternative, mode, time_limit=10.0):
    def customer_demand(scenario):
        return {
            i: record["demand"]
            for i, record in index_records(scenario["customers"], "customers").items()
        }

    if customer_demand(baseline) != customer_demand(alternative):
        raise ValueError("Both scenarios must have the same customer IDs and demand")

    before = solve_facility_location(baseline, mode, time_limit)
    after = solve_facility_location(alternative, mode, time_limit)
    report = {"mode": mode, "baseline": before, "alternative": after, "comparison": None}
    if "total_cost" not in before or "total_cost" not in after:
        return report

    before_sites = {row["facility_id"] for row in before["facilities"]}
    after_sites = {row["facility_id"] for row in after["facilities"]}
    before_assignments = {row["customer_id"]: row for row in before["assignments"]}
    report["comparison"] = {
        "both_optimal": before["status"] == after["status"] == "OPTIMAL",
        "cost_change": {
            key: after[key] - before[key] for key in ("total_cost", "transport_cost", "fixed_cost")
        },
        "opened": sorted(after_sites - before_sites),
        "closed": sorted(before_sites - after_sites),
        "reassigned": [
            {
                "customer_id": row["customer_id"], "demand": row["demand"],
                "from_facility": before_assignments[row["customer_id"]]["facility_id"],
                "to_facility": row["facility_id"],
            }
            for row in after["assignments"]
            if before_assignments[row["customer_id"]]["facility_id"] != row["facility_id"]
        ],
    }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("alternative", type=Path)
    parser.add_argument("--mode", choices=("p-median", "capacitated"), default="capacitated")
    parser.add_argument("--time-limit", type=float, default=10.0, help="Time limit per scenario in seconds")
    args = parser.parse_args()
    try:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        alternative = json.loads(args.alternative.read_text(encoding="utf-8"))
        report = compare_scenarios(baseline, alternative, args.mode, args.time_limit)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["comparison"] is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
