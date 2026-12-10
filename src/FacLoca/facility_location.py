"""Solve P-median or capacitated facility location using independent scenario data."""

import argparse
import json
import math
import sys
import tempfile
from pathlib import Path

from ortools.sat.python import cp_model


def read_integer(value, label, minimum=0):
    if type(value) is not int or not minimum <= value <= cp_model.INT_MAX:
        raise ValueError(f"{label} must be an integer between {minimum} and {cp_model.INT_MAX}")
    return value


def index_records(records, label):
    if not isinstance(records, list) or not records:
        raise ValueError(f"{label} must be a nonempty array")
    result = {}
    for record in records:
        identifier = record["id"]
        if not isinstance(identifier, str) or not identifier.strip() or identifier in result:
            raise ValueError(f"{label} IDs must be nonempty and unique strings")
        result[identifier] = record
    return result


def solve_facility_location(scenario, mode, time_limit=10.0):
    if mode not in ("p-median", "capacitated"):
        raise ValueError("Invalid optimization mode")
    if not math.isfinite(time_limit) or time_limit <= 0:
        raise ValueError("Time limit must be positive and finite")
    facilities = index_records(scenario["facilities"], "facilities")
    customers = index_records(scenario["customers"], "customers")
    demand = {i: read_integer(row["demand"], f"{i}.demand", 1) for i, row in customers.items()}
    costs = scenario["unit_transport_cost"]
    if set(costs) != set(customers) or any(set(costs[i]) != set(facilities) for i in customers):
        raise ValueError("Transport costs must cover every customer and facility")
    transport = {
        (i, j): demand[i] * read_integer(costs[i][j], f"unit_transport_cost[{i}][{j}]")
        for i in customers for j in facilities
    }
    if mode == "capacitated":
        capacity = {
            j: read_integer(row["capacity"], f"{j}.capacity") for j, row in facilities.items()
        }
        fixed = {
            j: read_integer(row["fixed_cost"], f"{j}.fixed_cost") for j, row in facilities.items()
        }
    else:
        p = read_integer(scenario["p"], "p", 1)
        if p > len(facilities):
            raise ValueError("p cannot exceed the number of facilities")
        fixed = dict.fromkeys(facilities, 0)
    if sum(transport.values()) + sum(fixed.values()) > cp_model.INT_MAX:
        raise ValueError("Scale down demand and costs to fit the integer objective")

    model = cp_model.CpModel()
    opened = {j: model.new_bool_var(f"open[{j}]") for j in facilities}
    assigned = {(i, j): model.new_bool_var(f"assign[{i},{j}]") for i, j in transport}
    for i in customers:
        model.add_exactly_one(assigned[i, j] for j in facilities)
    for j in facilities:
        for i in customers:
            model.add(assigned[i, j] <= opened[j])
        if mode == "capacitated":
            model.add(sum(demand[i] * assigned[i, j] for i in customers) <= capacity[j] * opened[j])
    if mode == "p-median":
        model.add(sum(opened.values()) == p)

    model.minimize(sum(transport[key] * variable for key, variable in assigned.items())
                   + sum(fixed[j] * opened[j] for j in facilities))
    validation_error = model.validate()
    if validation_error:
        raise ValueError(f"Invalid optimization model: {validation_error}")
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    status = solver.solve(model)
    result = {"mode": mode, "status": solver.status_name(status)}
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return result

    selected = [j for j in facilities if solver.boolean_value(opened[j])]
    assignments = [
        {"customer_id": i, "facility_id": j, "demand": demand[i], "transport_cost": cost}
        for (i, j), cost in transport.items() if solver.boolean_value(assigned[i, j])
    ]
    transport_total = sum(row["transport_cost"] for row in assignments)
    fixed_total = sum(fixed[j] for j in selected)
    result.update({
        "total_cost": transport_total + fixed_total,
        "transport_cost": transport_total,
        "fixed_cost": fixed_total,
        "facilities": [
            {"facility_id": j, "assigned_demand": sum(
                row["demand"] for row in assignments if row["facility_id"] == j
            )} | ({"capacity": capacity[j]} if mode == "capacitated" else {})
            for j in selected
        ],
        "assignments": assignments,
    })
    return result


def result_log(result, scenario, scenario_path, time_limit):
    statuses = {
        "OPTIMAL": "最適性を確認",
        "FEASIBLE": "実行可能解（最適性は未証明）",
        "INFEASIBLE": "条件を満たす解なし",
        "UNKNOWN": "探索上限内に解の有無を確定できず",
    }
    status = result["status"]
    lines = [
        "拠点配置最適化の結果",
        f"入力ファイル  {scenario_path.name}",
        f"モデル        {result['mode']}",
        f"探索上限      {time_limit:g} 秒",
        f"結果          {status}（{statuses.get(status, status)}）",
    ]
    if "facilities" not in result:
        return "\n".join(lines) + "\n"

    opened = {row["facility_id"] for row in result["facilities"]}
    closed = [row["id"] for row in scenario["facilities"] if row["id"] not in opened]
    fixed = f"{result['fixed_cost']:,}" if result["mode"] == "capacitated" else "対象外"
    lines.extend([
        "",
        f"総費用  {result['total_cost']:,}  |  輸送費  {result['transport_cost']:,}  |  固定費  {fixed}",
        "",
        "開設拠点",
    ])
    for row in result["facilities"]:
        j = row["facility_id"]
        demand = row["assigned_demand"]
        load = f"需要 {demand:,}"
        if "capacity" in row:
            load += f" / 容量 {row['capacity']:,}"
        lines.append(f"  {j}  {load}")
        for assignment in result["assignments"]:
            if assignment["facility_id"] == j:
                lines.append(
                    f"    {assignment['customer_id']}  "
                    f"需要 {assignment['demand']:,}  輸送費 {assignment['transport_cost']:,}"
                )
    lines.extend(["", "閉鎖拠点", "  " + ("、".join(closed) if closed else "なし")])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("--mode", choices=("p-median", "capacitated"), required=True)
    parser.add_argument("--time-limit", type=float, default=10.0)
    parser.add_argument("--log", type=Path, help="Save the report at a new path")
    arguments = sys.argv[1:]
    if not arguments:
        sample = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "facility_scenario.json"
        print("同梱の合成データで容量制約付き拠点配置を実行します。", file=sys.stderr)
        arguments = [str(sample), "--mode", "capacitated"]
    args = parser.parse_args(arguments)
    try:
        scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
        result = solve_facility_location(scenario, args.mode, args.time_limit)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    report = result_log(result, scenario, args.scenario, args.time_limit)
    try:
        if args.log is None:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", prefix="facility-location-", suffix=".log", delete=False,
            ) as log:
                log.write(report)
                log_path = Path(log.name)
        else:
            log_path = args.log
            with log_path.open("x", encoding="utf-8") as log:
                log.write(report)
    except OSError as error:
        print(f"結果ログを保存できません: {error}", file=sys.stderr)
        return 1
    print(file=sys.stderr)
    print(report, end="", file=sys.stderr)
    print(f"ログ保存先: {log_path.resolve()}", file=sys.stderr)
    return 0 if result["status"] in ("FEASIBLE", "OPTIMAL") else 1


if __name__ == "__main__":
    raise SystemExit(main())
