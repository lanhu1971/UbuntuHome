import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from src.delivery.delivery_plan import build_plan, with_road_network


class RoadDeliveryTests(unittest.TestCase):
    def setUp(self):
        fixtures = Path(__file__).parent / "fixtures"
        self.network = fixtures / "road_network.json"
        self.scenario = fixtures / "road_delivery_scenario.json"

    def test_cli_uses_restricted_road_network_costs(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "plan"
            network_file = Path(directory) / "network.json"
            network = json.loads(self.network.read_text())
            network["attribution"] = "© OpenStreetMap contributors"
            network_file.write_text(json.dumps(network))
            subprocess.run([
                sys.executable, "-m", "src.delivery.delivery_plan", "solve",
                str(self.scenario), str(output), "--road-network", str(network_file),
            ], check=True, capture_output=True, text=True)
            plan = json.loads((output / "plan.json").read_text())
            geojson = json.loads((output / "routes.geojson").read_text())
            kml = ET.parse(output / "delivery.kml")
            self.assertEqual(len(kml.findall(".//{*}Point")), 3)
            self.assertEqual(kml.find(".//{*}Document/{*}description").text,
                             network["attribution"])
            lines = kml.findall(".//{*}LineString/{*}coordinates")
            for line, feature in zip(lines, geojson["features"], strict=True):
                self.assertEqual([[float(v) for v in pair.split(",")[:2]]
                                  for pair in line.text.split()],
                                 feature["geometry"]["coordinates"])
            report = (output / "report.html").read_text()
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

    def test_compare_arrival_and_reversal_rules(self):
        output = subprocess.run([
            sys.executable, "-m", "src.delivery.compare_plans",
            str(self.scenario.with_name("road_side_scenario.json")), "--road-network",
            str(self.network.with_name("road_side_comparison.json")),
        ], check=True, capture_output=True, text=True)
        plans = json.loads(output.stdout)["plans"]
        for case, values in {
            "baseline": (6000, 12, 220), "left_only": (8000, 16, 260),
            "ban_only": (6000, 12, 220), "both": (9000, 18, 280),
        }.items():
            self.assertEqual(tuple(plans[case][k] for k in
                                   ("distance_m", "driving_min", "vehicle_cost")), values)
        self.assertEqual(plans["both"]["delta_from_baseline"],
                         {"distance_m": 3000, "driving_min": 6, "vehicle_cost": 60})

    def test_comparison_keeps_explicit_bans_and_reports_missing_solution(self):
        from src.delivery.compare_plans import compare_road_constraints

        scenario = json.loads(self.scenario.with_name("road_side_scenario.json").read_text())
        network = json.loads(self.network.with_name("road_side_comparison.json").read_text())
        network["forbidden_turns"] = [["west", "far", "east"]]
        plans = compare_road_constraints(scenario, network)["plans"]
        self.assertEqual(plans["left_only"]["distance_m"], 8000)
        self.assertEqual(plans["both"], {"solution_status": "no_solution_found",
                                         "delta_from_baseline": None})
        del scenario["vehicles"][0]["fixed_cost"]
        with self.assertRaises((KeyError, ValueError)):
            compare_road_constraints(scenario, network)
