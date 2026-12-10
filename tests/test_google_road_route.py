import unittest
from unittest.mock import patch

from src.integrations.google_road_route import fetch_road_geometry, route_request


class GoogleRoadRouteTests(unittest.TestCase):
    def setUp(self):
        depot = {"lat": 34.7, "lon": 135.5}
        self.stops = [depot, {"lat": 34.71, "lon": 135.52},
                      {"lat": 34.72, "lon": 135.48}, depot]

    @patch("src.integrations.google_road_route.requests.post")
    def test_preserves_stop_order_and_reads_road_geometry(self, post):
        geometry = {"type": "LineString", "coordinates": [[135.5, 34.7], [135.51, 34.7]]}
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"routes": [{"polyline": {"geoJsonLinestring": geometry}}]}
        payload = route_request(self.stops)
        result = fetch_road_geometry(payload, "mock")
        self.assertEqual(result, geometry)
        self.assertEqual(payload["origin"], payload["destination"])
        self.assertEqual([waypoint["location"]["latLng"]["longitude"]
                          for waypoint in payload["intermediates"]], [135.52, 135.48])
        self.assertFalse(payload["optimizeWaypointOrder"])
        post.assert_called_once()

    @patch("src.integrations.google_road_route.requests.post")
    def test_missing_key_and_invalid_route_do_not_request(self, post):
        with self.assertRaisesRegex(ValueError, "GOOGLE_MAPS_API_KEY"):
            fetch_road_geometry(route_request(self.stops), "")
        with self.assertRaisesRegex(ValueError, "active route"):
            route_request([self.stops[0], self.stops[0]])
        post.assert_not_called()

    @patch("src.integrations.google_road_route.requests.post")
    def test_rejects_empty_response(self, post):
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"routes": []}
        with self.assertRaisesRegex(ValueError, "valid road LineString"):
            fetch_road_geometry(route_request(self.stops), "mock")
