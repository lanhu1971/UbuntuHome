"""Request a single Google road route in the stop order of a delivery plan."""

import argparse
import json
import math
import os
import sys
from pathlib import Path

import requests

# VS Code's Run Python File starts this file outside its package.
if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "src.integrations"

from .google_matrix import waypoint


ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"


def route_request(stops):
    if not 3 <= len(stops) <= 27:
        raise ValueError("Select an active route with 1–25 intermediate stops")
    for stop in stops:
        for field, limit in (("lat", 90), ("lon", 180)):
            value = stop[field]
            if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > limit:
                raise ValueError(f"Invalid stop coordinate: {field}")
    return {
        "origin": waypoint(stops[0])["waypoint"],
        "destination": waypoint(stops[-1])["waypoint"],
        "intermediates": [waypoint(stop)["waypoint"] for stop in stops[1:-1]],
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_UNAWARE",
        "optimizeWaypointOrder": False,
        "polylineEncoding": "GEO_JSON_LINESTRING",
        "polylineQuality": "HIGH_QUALITY",
    }


def fetch_road_geometry(payload, api_key):
    """Return the response geometry for immediate display on a Google map."""
    if not api_key:
        raise ValueError("GOOGLE_MAPS_API_KEY is required for Routes API")
    try:
        response = requests.post(
            ROUTES_URL,
            json=payload,
            headers={
                "X-Goog-Api-Key": api_key,
                "X-Goog-FieldMask": "routes.polyline.geoJsonLinestring",
            },
            timeout=30,
            allow_redirects=False,
        )
    except requests.RequestException:
        raise ValueError("Routes API connection failed") from None
    if not 200 <= response.status_code < 300:
        raise ValueError(f"Routes API HTTP status: {response.status_code}")
    try:
        geometry = response.json()["routes"][0]["polyline"]["geoJsonLinestring"]
        if geometry["type"] != "LineString" or len(geometry["coordinates"]) < 2:
            raise ValueError
        for position in geometry["coordinates"]:
            if len(position) != 2 or not all(
                type(value) in (int, float) and math.isfinite(value) and abs(value) <= limit
                for value, limit in zip(position, (180, 90))
            ):
                raise ValueError
    except (KeyError, IndexError, TypeError, ValueError):
        raise ValueError("Routes API did not return a valid road LineString") from None
    return geometry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("vehicle_id", type=int)
    parser.add_argument("--request", action="store_true", help="Send one potentially billable request")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        route = next(
            (route for route in plan["routes"] if route["vehicle_id"] == args.vehicle_id), None
        )
        if route is None:
            raise ValueError("No route found for that vehicle ID")
        payload = route_request(route["stops"])
        if not args.request:
            print(f"Vehicle {args.vehicle_id}: {len(route['stops'])} stops; no API request sent")
            return
        fetch_road_geometry(payload, os.getenv("GOOGLE_MAPS_API_KEY"))
        print("Routes API road geometry validated in memory")
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
