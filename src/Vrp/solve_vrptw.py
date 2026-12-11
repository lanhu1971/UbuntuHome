
"""
VRPTW with Google Maps travel times and PostgreSQL/PostGIS.

Time unit: minutes since midnight.
Time windows constrain arrival/service start time.
Service time is included in transit to the next node.
"""

import sys
from pathlib import Path

from ortools.constraint_solver import pywrapcp, routing_enums_pb2
from sqlalchemy import text

# VS Code's Run Python File starts this file outside its package.
if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "src.Vrp"

from ..integrations.google_matrix import get_engine, get_google_matrix, load_locations

DEPOT_OPEN = 8 * 60
DEPOT_CLOSE = 17 * 60
MAX_WAIT = 9 * 60


def hhmm(minutes):
    minutes = int(minutes)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def load_customer_details():
    engine = get_engine()
    try:
        with engine.connect() as conn:
            rows = conn.execute(text("""
                SELECT customer_id, customer_name, demand,
                       service_time, tw_start, tw_end
                FROM customers
                ORDER BY customer_id
            """)).mappings().all()
            return [dict(row) for row in rows]
    finally:
        engine.dispose()


def load_vehicles():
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


def prepare_nodes():
    nodes = load_locations()
    customers = load_customer_details()

    if len(nodes) != len(customers) + 1:
        raise ValueError("Node/customer count mismatch")

    nodes[0]["service_time"] = 0
    nodes[0]["tw_start"] = DEPOT_OPEN
    nodes[0]["tw_end"] = DEPOT_CLOSE

    for node, customer in zip(nodes[1:], customers):
        if node["name"] != customer["customer_name"]:
            raise ValueError("Customer ordering mismatch")

        node["service_time"] = int(customer["service_time"])
        node["tw_start"] = int(customer["tw_start"])
        node["tw_end"] = int(customer["tw_end"])

        if node["service_time"] < 0:
            raise ValueError("Negative service time")
        if node["tw_start"] > node["tw_end"]:
            raise ValueError("Invalid time window")

    return nodes


def shipment_load_changes(nodes, pairs):
    changes = {node["id"]: -node["demand"] for node in nodes}
    for pair in pairs:
        changes[pair["pickup_id"]] = pair["quantity"]
        changes[pair["delivery_id"]] = -pair["quantity"]
    return changes


def solve_vrptw(nodes, vehicles, duration_seconds, *, capture_schedule=False, depot_ids=None,
                 minimize_vehicle_cost=False, pickup_deliveries=(), forbidden_arcs=()):
    n = len(nodes)
    v = len(vehicles)

    if v == 0:
        raise ValueError("No vehicles found")

    if depot_ids is None:
        if any(
            vehicle["start_depot_id"] != 1 or vehicle["end_depot_id"] != 1
            for vehicle in vehicles
        ):
            raise ValueError("This demo requires depot_id=1")
        starts = ends = [0] * v
        windows = {0: (DEPOT_OPEN, DEPOT_CLOSE)}
    else:
        depot_indices = {node["id"]: i for i, node in enumerate(nodes) if node["id"] in depot_ids}
        starts = [depot_indices[vehicle["start_depot_id"]] for vehicle in vehicles]
        ends = [depot_indices[vehicle["end_depot_id"]] for vehicle in vehicles]
        windows = {i: (nodes[i]["tw_start"], nodes[i]["tw_end"]) for i in depot_indices.values()}

    customer_indices = [i for i in range(n) if i not in windows]
    vehicle_indices = {vehicle.get("id"): index for index, vehicle in enumerate(vehicles)}
    endpoint_windows = []
    for vehicle, start, end in zip(vehicles, starts, ends, strict=True):
        shift_start, shift_end = vehicle.get("shift", (0, 1440))
        endpoints = []
        for depot in (start, end):
            opens, closes = windows[depot]
            lower, upper = max(opens, shift_start), min(closes, shift_end)
            if lower > upper:
                raise ValueError("Vehicle shift does not overlap its depot window")
            endpoints.append((lower, upper))
        endpoint_windows.append(endpoints)

    # Round each travel time up to a whole minute.
    travel = [
        [(int(seconds) + 59) // 60 for seconds in row]
        for row in duration_seconds
    ]

    manager = pywrapcp.RoutingIndexManager(n, v, starts, ends)
    routing = pywrapcp.RoutingModel(manager)
    if forbidden_arcs:
        indexes_by_node = {}
        for index in range(manager.GetNumberOfIndices()):
            indexes_by_node.setdefault(manager.IndexToNode(index), []).append(index)
        for origin, destination in forbidden_arcs:
            for index in indexes_by_node[origin]:
                if not routing.IsEnd(index):
                    routing.NextVar(index).RemoveValues(indexes_by_node[destination])

    def travel_callback(from_index, to_index):
        i = manager.IndexToNode(from_index)
        j = manager.IndexToNode(to_index)
        return travel[i][j]

    travel_id = routing.RegisterTransitCallback(travel_callback)
    if minimize_vehicle_cost:
        for vehicle_id, vehicle in enumerate(vehicles):
            rate = vehicle["cost_per_driving_minute"]
            cost_id = routing.RegisterTransitCallback(
                lambda origin, destination, rate=rate: rate * travel_callback(origin, destination)
            )
            routing.SetArcCostEvaluatorOfVehicle(cost_id, vehicle_id)
            routing.SetFixedCostOfVehicle(vehicle["fixed_cost"], vehicle_id)
    else:
        routing.SetArcCostEvaluatorOfAllVehicles(travel_id)
    for vehicle_id, (start, end) in enumerate(zip(starts, ends, strict=True)):
        if start != end:
            routing.SetVehicleUsedWhenEmpty(True, vehicle_id)

    def time_callback(from_index, to_index):
        i = manager.IndexToNode(from_index)
        j = manager.IndexToNode(to_index)
        return travel[i][j] + nodes[i]["service_time"]

    time_id = routing.RegisterTransitCallback(time_callback)

    routing.AddDimension(
        time_id,
        MAX_WAIT,
        max(close for _, close in windows.values()),
        False,
        "Time",
    )

    time_dim = routing.GetDimensionOrDie("Time")

    for node_id in customer_indices:
        index = manager.NodeToIndex(node_id)
        time_dim.CumulVar(index).SetRange(
            nodes[node_id]["tw_start"],
            nodes[node_id]["tw_end"],
        )

        if "allowed_vehicle_ids" in nodes[node_id]:
            allowed = [vehicle_indices[vehicle_id] for vehicle_id in nodes[node_id]["allowed_vehicle_ids"]]
            routing.VehicleVar(index).SetValues(allowed)

    if capture_schedule:
        for node_id in customer_indices:
            index = manager.NodeToIndex(node_id)
            routing.AddVariableMinimizedByFinalizer(time_dim.CumulVar(index))

    for vehicle_id in range(v):
        start = routing.Start(vehicle_id)
        end = routing.End(vehicle_id)

        start_window, end_window = endpoint_windows[vehicle_id]
        time_dim.CumulVar(start).SetRange(*start_window)
        time_dim.CumulVar(end).SetRange(*end_window)

        routing.AddVariableMinimizedByFinalizer(
            time_dim.CumulVar(start)
        )
        routing.AddVariableMinimizedByFinalizer(
            time_dim.CumulVar(end)
        )

    load_changes = shipment_load_changes(nodes, pickup_deliveries) if pickup_deliveries else None

    def demand_callback(index):
        node_id = manager.IndexToNode(index)
        node = nodes[node_id]
        return load_changes[node["id"]] if load_changes is not None else int(node["demand"])

    demand_id = routing.RegisterUnaryTransitCallback(
        demand_callback
    )

    routing.AddDimensionWithVehicleCapacity(
        demand_id,
        0,
        [int(vehicle["capacity"]) for vehicle in vehicles],
        not pickup_deliveries,
        "Capacity",
    )

    if pickup_deliveries:
        capacity_dim = routing.GetDimensionOrDie("Capacity")
        for vehicle_id in range(v):
            capacity_dim.CumulVar(routing.End(vehicle_id)).SetValue(0)

        routing.AddConstantDimension(1, n + 1, True, "VisitOrder")
        sequence = routing.GetDimensionOrDie("VisitOrder")
        node_positions = {node["id"]: i for i, node in enumerate(nodes)}
        solver = routing.solver()
        for pair in pickup_deliveries:
            pickup = manager.NodeToIndex(node_positions[pair["pickup_id"]])
            delivery = manager.NodeToIndex(node_positions[pair["delivery_id"]])
            routing.AddPickupAndDelivery(pickup, delivery)
            solver.Add(routing.VehicleVar(pickup) == routing.VehicleVar(delivery))
            solver.Add(sequence.CumulVar(pickup) < sequence.CumulVar(delivery))

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy
        .PARALLEL_CHEAPEST_INSERTION
    )
    params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic
        .GUIDED_LOCAL_SEARCH
    )
    params.time_limit.seconds = 10

    solution = routing.SolveWithParameters(params)

    if solution is None:
        print("No feasible VRPTW solution found.")
        print("Check customer windows, capacity, and travel times.")
        return

    total_travel = 0
    schedules = []

    print("\n========== VRPTW SOLUTION ==========")

    for vehicle_id, vehicle in enumerate(vehicles):
        index = routing.Start(vehicle_id)
        route_load = 0
        route_travel = 0
        schedule = []

        print(f"\n{vehicle['vehicle_name']}")

        while not routing.IsEnd(index):
            node_id = manager.IndexToNode(index)
            node = nodes[node_id]
            time_var = time_dim.CumulVar(index)
            arrival = solution.Min(time_var)

            if capture_schedule:
                if arrival != solution.Max(time_var):
                    raise RuntimeError("Schedule time is not fixed")
                schedule.append((node_id, arrival))

            next_index = solution.Value(
                routing.NextVar(index)
            )
            next_id = manager.IndexToNode(next_index)

            print(
                f"  {hhmm(arrival)}  "
                f"{node['name']} "
                f"(service={node['service_time']} min)"
            )

            if load_changes is None:
                route_load += int(node["demand"])
            else:
                onboard = solution.Value(capacity_dim.CumulVar(index))
                route_load = max(route_load, onboard, onboard + load_changes[node["id"]])
            route_travel += travel[node_id][next_id]
            index = next_index

        finish_var = time_dim.CumulVar(index)
        finish = solution.Min(finish_var)
        if capture_schedule:
            if finish != solution.Max(finish_var):
                raise RuntimeError("Return time is not fixed")
            schedule.append((ends[vehicle_id], finish))
            schedules.append(schedule)
        print(f"  {hhmm(finish)}  {nodes[ends[vehicle_id]]['name']} (return)")
        print(f"  Load: {route_load}/{vehicle['capacity']}")
        print(f"  Driving time: {route_travel} min")

        total_travel += route_travel

    print(f"\nTotal driving time: {total_travel} min")
    print("All customer time windows satisfied.")
    if capture_schedule:
        return schedules


def main():
    nodes = prepare_nodes()
    vehicles = load_vehicles()

    print("=== VRPTW Input ===")
    print("Depot:", hhmm(DEPOT_OPEN), "-", hhmm(DEPOT_CLOSE))

    for node in nodes[1:]:
        print(
            f"{node['name']}: "
            f"{hhmm(node['tw_start'])}-"
            f"{hhmm(node['tw_end'])}, "
            f"demand={node['demand']}, "
            f"service={node['service_time']} min"
        )

    elements = len(nodes) ** 2
    answer = input(
        f"\nRequest {elements} billable Google Maps "
        "route elements? [yes/no]: "
    )

    if answer.strip().lower() != "yes":
        print("Cancelled.")
        return

    _, duration_seconds = get_google_matrix(nodes)
    solve_vrptw(nodes, vehicles, duration_seconds)


if __name__ == "__main__":
    main()
