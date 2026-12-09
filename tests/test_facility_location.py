import copy
import json
import unittest
from pathlib import Path

from facility_location import solve_facility_location


class FacilityLocationTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "fixtures" / "facility_scenario.json"
        self.scenario = json.loads(path.read_text(encoding="utf-8"))

    def test_p_median_opens_one_facility(self):
        result = solve_facility_location(self.scenario, "p-median")
        self.assertEqual(result["status"], "OPTIMAL")
        self.assertEqual(result["total_cost"], 26)
        self.assertEqual(result["facilities"], [{"facility_id": "east", "assigned_demand": 7}])

    def test_capacitated_mode_accounts_for_fixed_costs_and_capacity(self):
        result = solve_facility_location(self.scenario, "capacitated")
        self.assertEqual(result["status"], "OPTIMAL")
        self.assertEqual((result["transport_cost"], result["fixed_cost"], result["total_cost"]), (10, 10, 20))
        self.assertEqual([row["facility_id"] for row in result["assignments"]], ["west", "east"])
        self.assertTrue(all(row["assigned_demand"] <= row["capacity"] for row in result["facilities"]))

        scenario = copy.deepcopy(self.scenario)
        scenario["facilities"][0]["fixed_cost"] = 50
        result = solve_facility_location(scenario, "capacitated")
        self.assertEqual(result["total_cost"], 32)
        self.assertEqual([row["facility_id"] for row in result["facilities"]], ["east"])

    def test_infeasible_when_no_facility_can_serve_a_customer(self):
        for facility in self.scenario["facilities"]:
            facility["capacity"] = 3
        self.assertEqual(
            solve_facility_location(self.scenario, "capacitated"),
            {"mode": "capacitated", "status": "INFEASIBLE"},
        )

    def test_incomplete_cost_matrix_is_rejected(self):
        del self.scenario["unit_transport_cost"]["customer-a"]["east"]
        with self.assertRaisesRegex(ValueError, "Transport costs"):
            solve_facility_location(self.scenario, "p-median")
