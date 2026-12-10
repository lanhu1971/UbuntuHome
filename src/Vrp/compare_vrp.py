
"""
Compare distance-minimizing and time-minimizing CVRP.

PostgreSQL/PostGIS -> Google Maps Routes API -> OR-Tools
"""

import sys
from pathlib import Path

from ortools.constraint_solver import pywrapcp, routing_enums_pb2
from sqlalchemy import text

# VS Code's Run Python File starts this file outside its package.
if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "src.Vrp"

from ..integrations.google_matrix import (
    get_engine,
    get_google_matrix,
    load_locations,
)


def load_vehicles():
    """Load vehicle capacities and depot IDs."""
    engine = get_engine()
    try:
        with engine.connect() as conn:
            rows = conn.execute(text("""
                SELECT vehicle_id, vehicle_name, capacity,
                       start_depot_id, end_depot_id
                FROM vehicles
                ORDER BY vehicle_id
            """)).mappings().all()
            return [dict(row) for row in rows]
    finally:
        engine.dispose()


def optimize(nodes, vehicles, cost_matrix,
             distance_matrix, duration_matrix):
    """Solve CVRP with the supplied objective matrix."""

    manager = pywrapcp.RoutingIndexManager(
        len(nodes), len(vehicles), 0
    )
    routing = pywrapcp.RoutingModel(manager)

    def cost_callback(from_index, to_index):
        i = manager.IndexToNode(from_index)
        j = manager.IndexToNode(to_index)
        return int(cost_matrix[i][j])

    cost_id = routing.RegisterTransitCallback(cost_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(cost_id)

    def demand_callback(index):
        node = manager.IndexToNode(index)
        return int(nodes[node]["demand"])

    demand_id = routing.RegisterUnaryTransitCallback(demand_callback)

    routing.AddDimensionWithVehicleCapacity(
        demand_id,
        0,
        [int(v["capacity"]) for v in vehicles],
        True,
        "Capacity",
    )

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    params.time_limit.seconds = 5

    solution = routing.SolveWithParameters(params)

    if solution is None:
        print("No feasible solution found.")
        return None

    total_distance = 0
    total_duration = 0
    total_load = 0

    for vehicle_index, vehicle in enumerate(vehicles):
        index = routing.Start(vehicle_index)

        route = []
        route_distance = 0
        route_duration = 0
        route_load = 0

        while not routing.IsEnd(index):
            i = manager.IndexToNode(index)
            route.append(nodes[i]["name"])
            route_load += int(nodes[i]["demand"])

            next_index = solution.Value(routing.NextVar(index))
            j = manager.IndexToNode(next_index)

            route_distance += distance_matrix[i][j]
            route_duration += duration_matrix[i][j]

            index = next_index

        route.append(nodes[manager.IndexToNode(index)]["name"])

        total_distance += route_distance
        total_duration += route_duration
        total_load += route_load

        print(f"\n{vehicle['vehicle_name']}")
        print(" -> ".join(route))
        print(f"Load: {route_load}/{vehicle['capacity']}")
        print(f"Distance: {route_distance / 1000:.2f} km")
        print(f"Driving time: {route_duration / 60:.1f} min")

    print("\n--- Total ---")
    print(f"Total load: {total_load}")
    print(f"Total distance: {total_distance / 1000:.2f} km")
    print(f"Total driving time: {total_duration / 60:.1f} min")

    return total_distance, total_duration


def main():
    nodes = load_locations()
    vehicles = load_vehicles()

    if not vehicles:
        raise RuntimeError("No vehicles found in database.")

    if any(
        v["start_depot_id"] != 1 or v["end_depot_id"] != 1
        for v in vehicles
    ):
        raise ValueError(
            "This demo assumes all vehicles use depot_id=1."
        )

    print("=== SCM CVRP Comparison ===")
    print("Locations:", len(nodes))
    print("Vehicles:", len(vehicles))
    print("Total demand:", sum(n["demand"] for n in nodes))
    print("Total capacity:", sum(v["capacity"] for v in vehicles))

    elements = len(nodes) ** 2
    answer = input(
        f"\nRequest {elements} billable Google Maps "
        "route elements? [yes/no]: "
    )
    if answer.strip().lower() != "yes":
        print("Cancelled.")
        return

    distance_matrix, duration_matrix = get_google_matrix(nodes)

    print("\n========== MINIMIZE DISTANCE ==========")
    distance_result = optimize(
        nodes, vehicles,
        distance_matrix, distance_matrix, duration_matrix
    )

    print("\n========== MINIMIZE DRIVING TIME ==========")
    duration_result = optimize(
        nodes, vehicles,
        duration_matrix, distance_matrix, duration_matrix
    )

    if distance_result and duration_result:
        print("\n========== COMPARISON ==========")
        print(
            f"Distance objective: "
            f"{distance_result[0] / 1000:.2f} km, "
            f"{distance_result[1] / 60:.1f} min"
        )
        print(
            f"Time objective:     "
            f"{duration_result[0] / 1000:.2f} km, "
            f"{duration_result[1] / 60:.1f} min"
        )


if __name__ == "__main__":
    main()
