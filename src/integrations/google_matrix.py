
"""
Google Maps Route Matrix for SCM Optimization

PostgreSQL/PostGIS -> Google Maps Routes API
-> Distance matrix (meters)
-> Duration matrix (seconds)

The matrices are kept in memory, not saved permanently.
"""

import os
import re
import requests

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


load_dotenv()

API_URL = (
    "https://routes.googleapis.com/"
    "distanceMatrix/v2:computeRouteMatrix"
)


# --------------------------------------------------
# 1. PostgreSQL connection
# --------------------------------------------------

def get_engine():
    url = URL.create(
        "postgresql+psycopg",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME"),
    )

    return create_engine(url)


# --------------------------------------------------
# 2. Load locations from PostGIS
# --------------------------------------------------

def load_locations():
    engine = get_engine()

    with engine.connect() as conn:
        depots = conn.execute(text("""
            SELECT
                depot_id AS id,
                depot_name AS name,
                ST_Y(location::geometry) AS lat,
                ST_X(location::geometry) AS lon
            FROM depots
            ORDER BY depot_id
        """)).mappings().all()

        customers = conn.execute(text("""
            SELECT
                customer_id AS id,
                customer_name AS name,
                demand,
                ST_Y(location::geometry) AS lat,
                ST_X(location::geometry) AS lon
            FROM customers
            ORDER BY customer_id
        """)).mappings().all()

    engine.dispose()

    if len(depots) != 1:
        raise ValueError(
            "This demo requires exactly one depot."
        )

    nodes = [{
        "name": depots[0]["name"],
        "lat": float(depots[0]["lat"]),
        "lon": float(depots[0]["lon"]),
        "demand": 0,
    }]

    for customer in customers:
        nodes.append({
            "name": customer["name"],
            "lat": float(customer["lat"]),
            "lon": float(customer["lon"]),
            "demand": int(customer["demand"]),
        })

    return nodes


# --------------------------------------------------
# 3. Convert node to Google Maps waypoint
# --------------------------------------------------

def waypoint(node):
    return {
        "waypoint": {
            "location": {
                "latLng": {
                    "latitude": node["lat"],
                    "longitude": node["lon"],
                }
            }
        }
    }


# --------------------------------------------------
# 4. Convert duration string to seconds
# --------------------------------------------------

def parse_duration(value):
    """
    Examples:
        '120s'   -> 120
        '120.5s' -> 121
        '0s'     -> 0
    """
    match = re.fullmatch(
        r"(\d+(?:\.\d+)?)s",
        value
    )

    if not match:
        raise ValueError(
            f"Unexpected duration format: {value}"
        )

    import math
    return math.ceil(float(match.group(1)))


# --------------------------------------------------
# 5. Google Maps Route Matrix
# --------------------------------------------------

def get_google_matrix(nodes):
    api_key = os.getenv("GOOGLE_MAPS_API_KEY")

    if not api_key:
        raise RuntimeError(
            "GOOGLE_MAPS_API_KEY is missing in .env"
        )

    n = len(nodes)

    if n < 2:
        raise ValueError(
            "At least two locations are required."
        )

    if n * n > 625:
        raise ValueError(
            "Too many route elements for this demo."
        )

    payload = {
        "origins": [
            waypoint(node) for node in nodes
        ],
        "destinations": [
            waypoint(node) for node in nodes
        ],
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_UNAWARE",
    }

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": (
            "originIndex,destinationIndex,"
            "status,condition,distanceMeters,duration"
        ),
    }

    print("\nCalling Google Maps Routes API...")

    response = requests.post(
        API_URL,
        json=payload,
        headers=headers,
        timeout=90,
    )

    try:
        response.raise_for_status()
    except requests.HTTPError:
        print(
            "Google Maps API HTTP status:",
            response.status_code
        )
        # Do not print credentials or request headers.
        raise

    results = response.json()

    if not isinstance(results, list):
        raise RuntimeError(
            f"Unexpected API response: {results}"
        )

    distance = [
        [None for _ in range(n)]
        for _ in range(n)
    ]

    duration = [
        [None for _ in range(n)]
        for _ in range(n)
    ]

    # Same-location travel is zero in this demo.
    for i in range(n):
        distance[i][i] = 0
        duration[i][i] = 0

    # --------------------------------------------------
    # 6. Parse each route matrix element
    # --------------------------------------------------

    for item in results:
        i = item.get("originIndex")
        j = item.get("destinationIndex")

        if not isinstance(i, int) or not isinstance(j, int):
            raise RuntimeError(
                f"Missing route indices: {item}"
            )

        if not (0 <= i < n and 0 <= j < n):
            raise RuntimeError(
                f"Invalid route indices: {i}->{j}"
            )

        # The diagonal is defined as zero for this demo.
        # Google may omit fields for identical locations.
        if i == j:
            continue

        condition = item.get("condition")

        if condition != "ROUTE_EXISTS":
            raise RuntimeError(
                f"Route unavailable: {i}->{j}, "
                f"condition={condition}, "
                f"status={item.get('status')}"
            )

        # Avoid KeyError if Google omits fields.
        if (
            "distanceMeters" not in item
            or "duration" not in item
        ):
            raise RuntimeError(
                f"Incomplete route data: {i}->{j}, "
                f"response={item}"
            )

        distance[i][j] = int(
            item["distanceMeters"]
        )

        duration[i][j] = parse_duration(
            item["duration"]
        )

    # --------------------------------------------------
    # 7. Validate the complete matrices
    # --------------------------------------------------

    missing = []

    for i in range(n):
        for j in range(n):
            if (
                distance[i][j] is None
                or duration[i][j] is None
            ):
                missing.append((i, j))

    if missing:
        raise RuntimeError(
            f"Missing matrix elements: {missing}"
        )

    print("Google Maps Route Matrix OK")

    return distance, duration


# --------------------------------------------------
# 8. Print matrix
# --------------------------------------------------

def print_matrix(title, matrix, nodes):
    print(f"\n=== {title} ===")

    print(
        "Node order:",
        [node["name"] for node in nodes]
    )

    for i, row in enumerate(matrix):
        print(
            f"{i:2d} {nodes[i]['name']:15s} {row}"
        )


# --------------------------------------------------
# 9. Main
# --------------------------------------------------

def main():
    nodes = load_locations()

    print("\n=== SCM Locations ===")

    for i, node in enumerate(nodes):
        print(
            f"{i}: {node['name']} "
            f"({node['lat']}, {node['lon']}) "
            f"demand={node['demand']}"
        )

    elements = len(nodes) ** 2

    print(
        f"\nMatrix size: "
        f"{len(nodes)} x {len(nodes)}"
    )

    print(f"Requested elements: {elements}")

    answer = input(
        f"\nRequest {elements} billable "
        "Google Maps route elements? [yes/no]: "
    )

    if answer.strip().lower() != "yes":
        print("Cancelled.")
        return

    distances, durations = get_google_matrix(
        nodes
    )

    print_matrix(
        "Distance Matrix (meters)",
        distances,
        nodes
    )

    print_matrix(
        "Duration Matrix (seconds)",
        durations,
        nodes
    )

    print("\n=== Summary ===")
    print("Locations:", len(nodes))
    print("Distance matrix: OK")
    print("Duration matrix: OK")
    print("Ready for OR-Tools CVRP.")


if __name__ == "__main__":
    main()
