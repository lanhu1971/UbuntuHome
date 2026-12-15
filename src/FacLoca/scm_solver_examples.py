"""Run the Excel Solver examples with OR-Tools GLOP and SCIP."""

import argparse
import json
import math
import sys
from pathlib import Path

from ortools.linear_solver import pywraplp

# VS Code's Run Python File starts this file outside its package.
if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "src.FacLoca"

from .facility_location import index_records


def shipment_profit():
    solver = pywraplp.Solver.CreateSolver("GLOP")
    a = solver.NumVar(0, solver.infinity(), "store_a")
    b = solver.NumVar(0, solver.infinity(), "store_b")
    solver.Add(a + b <= 50)
    solver.Add(10 * a + 20 * b <= 700)
    solver.Maximize(140 * a + 150 * b)
    if solver.Solve() != pywraplp.Solver.OPTIMAL:
        raise RuntimeError("The reference shipment LP did not solve to optimality")
    return {
        "status": "OPTIMAL", "store_a": a.solution_value(), "store_b": b.solution_value(),
        "profit": solver.Objective().Value(),
    }


def nonnegative(value, label, minimum=0):
    if type(value) not in (int, float) or not math.isfinite(value) or value < minimum:
        raise ValueError(f"{label} must be a finite number >= {minimum}")
    return value


def cost_matrix(data, rows, columns, label):
    if set(data) != set(rows) or any(set(data[i]) != set(columns) for i in rows):
        raise ValueError(f"{label} must cover every origin and destination")
    return {
        (i, j): nonnegative(data[i][j], f"{label}[{i}][{j}]")
        for i in rows for j in columns
    }


def two_echelon_network(scenario, time_limit=10.0):
    if not math.isfinite(time_limit) or time_limit <= 0:
        raise ValueError("Time limit must be positive and finite")
    factories = index_records(scenario["factories"], "factories")
    centers = index_records(scenario["distribution_centers"], "distribution_centers")
    customers = index_records(scenario["customers"], "customers")
    demand = {k: nonnegative(row["demand"], f"{k}.demand") for k, row in customers.items()}
    total_demand = sum(demand.values())
    if not math.isfinite(total_demand) or total_demand <= 0:
        raise ValueError("Total demand must be positive and finite")
    factory_capacity = {
        i: nonnegative(row["capacity"], f"{i}.capacity") for i, row in factories.items()
    }
    center_capacity = {
        j: min(total_demand, nonnegative(row.get("capacity", total_demand), f"{j}.capacity"))
        for j, row in centers.items()
    }
    factory_fixed = {i: nonnegative(row["fixed_cost"], f"{i}.fixed_cost") for i, row in factories.items()}
    center_fixed = {j: nonnegative(row["fixed_cost"], f"{j}.fixed_cost") for j, row in centers.items()}
    inbound_cost = cost_matrix(scenario["inbound_unit_cost"], factories, centers, "inbound_unit_cost")
    outbound_cost = cost_matrix(scenario["outbound_unit_cost"], centers, customers, "outbound_unit_cost")

    solver = pywraplp.Solver.CreateSolver("SCIP")
    if solver is None:
        raise RuntimeError("OR-Tools SCIP backend is unavailable")
    solver.SetTimeLimit(max(1, round(time_limit * 1000)))
    open_factory = {i: solver.BoolVar(f"factory[{i}]") for i in factories}
    open_center = {j: solver.BoolVar(f"dc[{j}]") for j in centers}
    inbound = {
        (i, j): solver.NumVar(0, min(factory_capacity[i], center_capacity[j]), f"inbound[{i},{j}]")
        for i, j in inbound_cost
    }
    outbound = {
        (j, k): solver.NumVar(0, min(center_capacity[j], demand[k]), f"outbound[{j},{k}]")
        for j, k in outbound_cost
    }
    for i in factories:
        shipped = sum(inbound[i, j] for j in centers)
        solver.Add(shipped <= factory_capacity[i] * open_factory[i])
        if "fixed_shipment" in factories[i]:
            solver.Add(shipped == nonnegative(factories[i]["fixed_shipment"], f"{i}.fixed_shipment"))
    for k in customers:
        solver.Add(sum(outbound[j, k] for j in centers) == demand[k])
    for j in centers:
        in_flow = sum(inbound[i, j] for i in factories)
        out_flow = sum(outbound[j, k] for k in customers)
        solver.Add(in_flow == out_flow)
        solver.Add(out_flow <= center_capacity[j] * open_center[j])
        if "fixed_shipment" in centers[j]:
            solver.Add(out_flow == nonnegative(centers[j]["fixed_shipment"], f"{j}.fixed_shipment"))

    cost_terms = {
        "factory_fixed": sum(factory_fixed[i] * open_factory[i] for i in factories),
        "dc_fixed": sum(center_fixed[j] * open_center[j] for j in centers),
        "inbound_transport": sum(inbound_cost[key] * var for key, var in inbound.items()),
        "outbound_transport": sum(outbound_cost[key] * var for key, var in outbound.items()),
    }
    solver.Minimize(sum(cost_terms.values()))
    status = solver.Solve()
    status_names = {
        solver.OPTIMAL: "OPTIMAL", solver.FEASIBLE: "FEASIBLE",
        solver.INFEASIBLE: "INFEASIBLE", solver.UNBOUNDED: "UNBOUNDED",
        solver.ABNORMAL: "ABNORMAL", solver.MODEL_INVALID: "MODEL_INVALID",
        solver.NOT_SOLVED: "NOT_SOLVED",
    }
    result = {"status": status_names[status]}
    if status not in (solver.OPTIMAL, solver.FEASIBLE):
        return result
    open_factories = [i for i, var in open_factory.items() if var.solution_value() > 0.5]
    open_centers = [j for j, var in open_center.items() if var.solution_value() > 0.5]
    result.update(
        total_cost=solver.Objective().Value(),
        costs={key: term.solution_value() for key, term in cost_terms.items()},
        open_factories=open_factories,
        closed_factories=[i for i in factories if i not in open_factories],
        open_distribution_centers=open_centers,
        closed_distribution_centers=[j for j in centers if j not in open_centers],
        inbound=[{"factory_id": i, "dc_id": j, "quantity": var.solution_value()}
                 for (i, j), var in inbound.items() if var.solution_value() > 0],
        outbound=[{"dc_id": j, "customer_id": k, "quantity": var.solution_value()}
                  for (j, k), var in outbound.items() if var.solution_value() > 0],
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("shipment")
    network = commands.add_parser("network")
    network.add_argument("scenario", type=Path)
    network.add_argument("--time-limit", type=float, default=10.0)
    args = parser.parse_args()
    try:
        if args.command == "shipment":
            result = shipment_profit()
        else:
            scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
            result = two_echelon_network(scenario, args.time_limit)
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["status"] in ("OPTIMAL", "FEASIBLE") else 1


if __name__ == "__main__":
    raise SystemExit(main())
