import os
import requests
from dotenv import load_dotenv


def main():
    load_dotenv()

    api_key = os.getenv("GOOGLE_MAPS_API_KEY")
    if not api_key:
        raise RuntimeError("GOOGLE_MAPS_API_KEY is not set")

    url = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"

    # Osaka Depot -> Customer A
    payload = {
        "origins": [{
            "waypoint": {
                "location": {
                    "latLng": {
                        "latitude": 34.6937,
                        "longitude": 135.5023
                    }
                }
            }
        }],
        "destinations": [{
            "waypoint": {
                "location": {
                    "latLng": {
                        "latitude": 34.7050,
                        "longitude": 135.5150
                    }
                }
            }
        }],
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_UNAWARE"
    }

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask":
            "originIndex,destinationIndex,status,condition,"
            "distanceMeters,duration"
    }

    response = requests.post(
        url,
        json=payload,
        headers=headers,
        timeout=30
    )
    response.raise_for_status()

    for item in response.json():
        if item.get("condition") != "ROUTE_EXISTS":
            raise RuntimeError(f"Route unavailable: {item}")

        print("Distance (m):", item["distanceMeters"])
        print("Duration:", item["duration"])


if __name__ == "__main__":
    main()
