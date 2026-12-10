import contextlib
import io
import json
import unittest
from pathlib import Path

from src.delivery.delivery_plan import build_plan, validate_input


class MultiDepotTests(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).parent / "fixtures" / "multi_depot_scenario.json"
        self.scenario = json.loads(fixture.read_text())

    def test_depot_windows_heterogeneous_capacities_and_different_end_depots(self):
        self.scenario["vehicles"][0]["end_depot_id"] = 20
        self.scenario["vehicles"][0]["shift"] = [485, 550]
        self.scenario["nodes"][2]["allowed_vehicle_ids"] = [1]
        self.scenario["vehicles"].append({
            "id": 3, "name": "Relocation vehicle", "capacity": 0,
            "start_depot_id": 10, "end_depot_id": 20,
        })
        with contextlib.redirect_stdout(io.StringIO()):
            west, east, relocation = build_plan(self.scenario)["routes"]
        self.assertEqual([stop["node_id"] for stop in west["stops"]], [10, 11, 20])
        self.assertEqual([stop["node_id"] for stop in east["stops"]], [20, 21, 20])
        self.assertEqual((west["load"], west["capacity"]), (2, 2))
        self.assertEqual((east["load"], east["capacity"]), (4, 5))
        self.assertGreaterEqual(west["stops"][0]["start_min"], 485)
        self.assertLessEqual(west["stops"][-1]["start_min"], 550)
        self.assertGreaterEqual(west["stops"][-1]["start_min"], 540)
        self.assertEqual(west["distance_m"], 6000)
        self.assertEqual([stop["node_id"] for stop in relocation["stops"]], [10, 20])
        self.assertEqual((relocation["load"], relocation["distance_m"], relocation["driving_min"]),
                         (0, 3600, 7))

    def test_endpoint_cannot_reference_a_customer(self):
        self.scenario["vehicles"][0]["end_depot_id"] = 11
        with self.assertRaisesRegex(ValueError, "declared depots"):
            validate_input(self.scenario)


    def test_shift_and_allowed_vehicle_validation(self):
        self.scenario["nodes"][2]["allowed_vehicle_ids"] = [99]
        with self.assertRaisesRegex(ValueError, "distinct IDs"):
            validate_input(self.scenario)
        self.scenario["nodes"][2]["allowed_vehicle_ids"] = [1]
        self.scenario["vehicles"][0]["shift"] = [610, 650]
        with self.assertRaisesRegex(ValueError, "does not overlap"):
            build_plan(self.scenario)


    def test_vehicle_cost_prefers_cheaper_eligible_vehicle(self):
        self.scenario["objective"] = "vehicle_cost"
        for vehicle in self.scenario["vehicles"]:
            vehicle.update(fixed_cost=50, cost_per_driving_minute=10)
        self.scenario["vehicles"].append({
            **self.scenario["vehicles"][1], "id": 3, "name": "Low-cost east vehicle",
            "fixed_cost": 5, "cost_per_driving_minute": 2,
        })
        with contextlib.redirect_stdout(io.StringIO()):
            plan = build_plan(self.scenario)
        west, east, cheap_east = plan["routes"]
        self.assertEqual(west["load"], 2)
        self.assertEqual(east["cost"], {"fixed": 0, "driving": 0, "total": 0})
        self.assertEqual(cheap_east["load"], 4)
        self.assertEqual(cheap_east["cost"], {"fixed": 5, "driving": 14, "total": 19})
        self.assertEqual(plan["total_vehicle_cost"], 139)
