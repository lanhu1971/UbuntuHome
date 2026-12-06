import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from ortools.constraint_solver import pywrapcp, routing_enums_pb2


load_dotenv()

url = URL.create(
    "postgresql+psycopg",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME"),
)

engine = create_engine(url)


def load_data():
    with engine.connect() as conn:
        depot = conn.execute(
            text("""
                SELECT
                    depot_id,
                    depot_name,
                    ST_Y(location::geometry) AS lat,
                    ST_X(location::geometry) AS lon
                FROM depots
                ORDER BY depot_id
                LIMIT 1
            """)
        ).mappings().one()

        customers = conn.execute(
            text("""
                SELECT
                    customer_id,
                    customer_name,
                    demand,
                    ST_Y(location::geometry) AS lat,
                    ST_X(location::geometry) AS lon
                FROM customers
                ORDER BY customer_id
            """)
        ).mappings().all()

        vehicles = conn.execute(
            text("""
                SELECT
                    vehicle_id,
                    vehicle_name,
                    capacity
                FROM vehicles
                ORDER BY vehicle_id
            """)
        ).mappings().all()

        # Node 0 = depot, Node 1... = customers
        nodes = [{
            "name": depot["depot_name"],
            "demand": 0,
            "lat": depot["lat"],
            "lon": depot["lon"],
        }]

        for customer in customers:
            nodes.append({
                "name": customer["customer_name"],
                "demand": customer["demand"],
                "lat": customer["lat"],
                "lon": customer["lon"],
            })

        # Calculate distance matrix in PostgreSQL/PostGIS.
        points = [
            f"ST_SetSRID(ST_MakePoint({n['lon']}, {n['lat']}),4326)::geography"
            for n in nodes
        ]

        distance_matrix = []

        for p1 in points:
            row = []
            for p2 in points:
                distance = conn.execute(
                    text(
                        f"SELECT ROUND(ST_Distance({p1}, {p2}))::INTEGER"
                    )
                ).scalar_one()
                row.append(distance)
            distance_matrix.append(row)

    return nodes, vehicles, distance_matrix


def solve():
    nodes, vehicles, distance_matrix = load_data()

    demands = [node["demand"] for node in nodes]
    capacities = [vehicle["capacity"] for vehicle in vehicles]

    manager = pywrapcp.RoutingIndexManager(
        len(nodes),
        len(vehicles),
        0
    )

    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return distance_matrix[from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(
        distance_callback
    )

    routing.SetArcCostEvaluatorOfAllVehicles(
        transit_callback_index
    )

    def demand_callback(from_index):
        from_node = manager.IndexToNode(from_index)
        return demands[from_node]

    demand_callback_index = routing.RegisterUnaryTransitCallback(
        demand_callback
    )

    routing.AddDimensionWithVehicleCapacity(
        demand_callback_index,
        0,
        capacities,
        True,
        "Capacity",
    )

    search_parameters = pywrapcp.DefaultRoutingSearchParameters()

    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )

    search_parameters.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )

    search_parameters.time_limit.seconds = 5

    solution = routing.SolveWithParameters(search_parameters)

    if solution is None:
        print("No solution found.")
        return

    total_distance = 0

    print("\n=== CVRP Solution ===")

    for vehicle_id, vehicle in enumerate(vehicles):
        index = routing.Start(vehicle_id)

        route = []
        route_distance = 0
        route_load = 0

        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)

            route.append(nodes[node]["name"])
            route_load += demands[node]

            previous_index = index
            index = solution.Value(routing.NextVar(index))

            route_distance += routing.GetArcCostForVehicle(
                previous_index,
                index,
                vehicle_id,
            )

        route.append(nodes[0]["name"])

        total_distance += route_distance

        print(f"\n{vehicle['vehicle_name']}")
        print(" -> ".join(route))
        print(f"Load: {route_load} / {vehicle['capacity']}")
        print(f"Distance: {route_distance / 1000:.2f} km")

    print(f"\nTotal distance: {total_distance / 1000:.2f} km")


if __name__ == "__main__":
    solve()
