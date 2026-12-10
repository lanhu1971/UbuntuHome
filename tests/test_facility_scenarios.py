import json
import unittest
from pathlib import Path
from unittest.mock import patch

from src.FacLoca.compare_scenarios import compare_scenarios


class FacilityScenarioComparisonTests(unittest.TestCase):
    def setUp(self):
        fixtures = Path(__file__).parent / "fixtures"
        self.baseline = json.loads((fixtures / "facility_scenario.json").read_text())
        self.alternative = json.loads((fixtures / "facility_consolidation.json").read_text())

    def test_consolidation_compares_cost_and_customer_assignment(self):
        comparison = compare_scenarios(self.baseline, self.alternative, "capacitated")["comparison"]
        self.assertTrue(comparison["both_optimal"])
        self.assertEqual(comparison["cost_change"], {
            "total_cost": 12, "transport_cost": 16, "fixed_cost": -4,
        })
        self.assertEqual(comparison["opened"], [])
        self.assertEqual(comparison["closed"], ["west"])
        self.assertEqual(comparison["reassigned"], [
            {"customer_id": "customer-a", "demand": 4, "from_facility": "west", "to_facility": "east"},
        ])

    def test_infeasible_alternative_has_no_comparison(self):
        self.alternative["facilities"][0]["capacity"] = 6
        report = compare_scenarios(self.baseline, self.alternative, "capacitated")
        self.assertEqual(report["alternative"]["status"], "INFEASIBLE")
        self.assertIsNone(report["comparison"])

    def test_rejects_different_demand(self):
        self.alternative["customers"][0]["demand"] = 5
        with self.assertRaisesRegex(ValueError, "same customer IDs and demand"):
            compare_scenarios(self.baseline, self.alternative, "capacitated")

    def test_feasible_comparison_marks_unproven_optimality(self):
        optimal_report = compare_scenarios(self.baseline, self.alternative, "capacitated")
        alternative = optimal_report["alternative"] | {"status": "FEASIBLE"}
        with patch("src.FacLoca.compare_scenarios.solve_facility_location",
                   side_effect=[optimal_report["baseline"], alternative]):
            report = compare_scenarios(self.baseline, self.alternative, "capacitated")
        self.assertFalse(report["comparison"]["both_optimal"])
