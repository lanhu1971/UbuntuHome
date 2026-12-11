import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.delivery.delivery_plan import build_plan, with_road_network


class RoadDeliveryTests(unittest.TestCase):
    def setUp(self):
        fixtures = Path(__file__).parent / "fixtures"
        self.network = fixtures / "road_network.json"
        self.scenario = fixtures / "road_delivery_scenario.json"

    def test_cli_uses_restricted_road_network_costs(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "plan"
            subprocess.run([
                sys.executable, "-m", "src.delivery.delivery_plan", "solve",
                str(self.scenario), str(output), "--road-network", str(self.network),
            ], check=True, capture_output=True, text=True)
            plan = json.loads((output / "plan.json").read_text())
            report = (output / "report.html").read_text()
            geojson = json.loads((output / "routes.geojson").read_text())
            self.assertIn("指定された道路ネットワーク", report)
        outbound = geojson["features"][0]
        self.assertEqual(outbound["properties"]["geometry_source"], "road_network")
        self.assertEqual(outbound["geometry"]["coordinates"],
                         [[135.49, 34.71], [135.50, 34.71], [135.51, 34.72], [135.52, 34.71]])
        route = plan["routes"][0]
        self.assertEqual([stop["node_id"] for stop in route["stops"]], [1, 2, 1])
        self.assertEqual((route["distance_m"], route["driving_min"]), (1000, 2))

    def test_delivery_matrices_and_geometry_share_allowed_terminal_approach(self):
        network = json.loads(self.network.read_text())
        network["forbidden_turns"] = []
        network["stop_approaches"] = {"east": ["detour"]}
        scenario = json.loads(self.scenario.read_text())
        adjusted, geometry = with_road_network(scenario, network, include_geometry=True)
        self.assertEqual(adjusted["distance_m"][0][1], 600)
        self.assertEqual(geometry[0][1][-2], network["coordinates"]["detour"])

    def test_disconnected_network_rejects_unreachable_return(self):
        network = json.loads(self.network.read_text())
        network["edges"].pop()
        scenario = json.loads(self.scenario.read_text())
        adjusted = with_road_network(scenario, network)
        self.assertEqual(adjusted["forbidden_arcs"], [[1, 0]])
        with self.assertRaisesRegex(ValueError, "No feasible"):
            build_plan(adjusted)

    def test_disconnected_depots_can_each_serve_their_local_customer(self):
        scenario = json.loads(self.scenario.with_name("multi_depot_scenario.json").read_text())
        names = ["west", "east", "west-customer", "east-customer"]
        coordinates = {}
        for node, name in zip(scenario["nodes"], names, strict=True):
            node["road_node_id"] = name
            coordinates[name] = [node["lon"], node["lat"]]
        network = {"coordinates": coordinates, "edges": [
            {"from": origin, "to": destination, "distance_m": 500, "duration_s": 60}
            for origin, destination in [
                ("west", "west-customer"), ("west-customer", "west"),
                ("east", "east-customer"), ("east-customer", "east"),
            ]
        ]}
        adjusted, geometry = with_road_network(scenario, network, include_geometry=True)
        self.assertEqual(len(adjusted["forbidden_arcs"]), 8)
        plan = build_plan(adjusted, road_geometry=geometry)
        self.assertEqual([[s["node_id"] for s in r["stops"]] for r in plan["routes"]],
                         [[10, 11, 10], [20, 21, 20]])
        self.assertEqual([r["distance_m"] for r in plan["routes"]], [1000, 1000])
