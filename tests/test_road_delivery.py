import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.delivery.delivery_plan import with_road_network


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
            self.assertTrue((output / "report.html").is_file())
        route = plan["routes"][0]
        self.assertEqual([stop["node_id"] for stop in route["stops"]], [1, 2, 1])
        self.assertEqual((route["distance_m"], route["driving_min"]), (1000, 2))

    def test_disconnected_network_reports_the_missing_direction(self):
        network = json.loads(self.network.read_text())
        network["edges"].pop()
        scenario = json.loads(self.scenario.read_text())
        with self.assertRaisesRegex(ValueError, "east -> west"):
            with_road_network(scenario, network)
