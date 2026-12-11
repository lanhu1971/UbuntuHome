import contextlib
import io
import json
import unittest
from pathlib import Path

from src.delivery.delivery_plan import build_plan, validate_input


class PickupDeliveryTests(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).parent / "fixtures" / "delivery_scenario.json"
        self.scenario = json.loads(fixture.read_text())
        self.scenario["nodes"][1]["demand"] = self.scenario["nodes"][2]["demand"] = 0
        self.scenario["pickup_deliveries"] = [{"pickup_id": 2, "delivery_id": 3, "quantity": 4}]

    def test_same_vehicle_pickup_before_delivery_and_peak_load(self):
        with contextlib.redirect_stdout(io.StringIO()):
            plan = build_plan(self.scenario)
        active, idle = plan["routes"]
        self.assertEqual([stop["node_id"] for stop in active["stops"]], [1, 2, 3, 1])
        self.assertEqual([stop["load_after"] for stop in active["stops"]], [0, 4, 0, 0])
        self.assertEqual((active["load"], idle["load"]), (4, 0))

    def test_repeated_endpoint_and_duplicate_demand_are_rejected(self):
        self.scenario["pickup_deliveries"][0]["delivery_id"] = 2
        with self.assertRaisesRegex(ValueError, "distinct"):
            validate_input(self.scenario)
        self.scenario["pickup_deliveries"][0]["delivery_id"] = 3
        self.scenario["nodes"][1]["demand"] = 1
        with self.assertRaisesRegex(ValueError, "must be zero"):
            validate_input(self.scenario)
