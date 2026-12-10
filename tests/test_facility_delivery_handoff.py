import json
import tempfile
import unittest
from pathlib import Path

from src.FacLoca.facility_location import solve_facility_location
from src.FacLoca.to_delivery import delivery_inputs, export_inputs


class FacilityDeliveryHandoffTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "fixtures"
        self.scenario = json.loads((path / "facility_scenario.json").read_text())
        self.routing = json.loads((path / "facility_routing.json").read_text())

    def test_separate_depots_preserve_demand_windows_and_directed_costs(self):
        result = solve_facility_location(self.scenario, "capacitated")
        inputs = delivery_inputs(self.scenario, result, self.routing)
        self.assertEqual(list(inputs), ["west", "east"])
        self.assertEqual(inputs["west"]["distance_m"], [[0, 1800], [1900, 0]])
        self.assertEqual(inputs["east"]["duration_s"], [[0, 180], [240, 0]])
        self.assertEqual(inputs["west"]["nodes"][1]["demand"], 4)
        self.assertEqual(inputs["east"]["nodes"][1]["tw_start"], 570)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "handoff"
            manifest = export_inputs(inputs, output, result["status"])
            records = manifest["delivery_scenarios"]
            self.assertEqual([record["facility_id"] for record in records], ["west", "east"])
            self.assertEqual(json.loads((output / records[0]["scenario_file"]).read_text()), inputs["west"])

    def test_unapproved_matrix_source_and_missing_vehicle_are_rejected(self):
        result = solve_facility_location(self.scenario, "capacitated")
        with self.assertRaisesRegex(ValueError, "independently supplied"):
            delivery_inputs(self.scenario, result, self.routing | {"input_source": "google"})
        self.routing["vehicles_by_facility"]["west"] = []
        with self.assertRaisesRegex(ValueError, "at least one vehicle"):
            delivery_inputs(self.scenario, result, self.routing)
