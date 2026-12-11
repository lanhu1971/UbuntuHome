import contextlib
import io
import json
import unittest
from pathlib import Path

from src.delivery.compare_plans import compare_plans


class DeliveryComparisonTests(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).parent / "fixtures" / "delivery_objective_comparison.json"
        self.scenario = json.loads(fixture.read_text(encoding="utf-8"))

    def test_compares_both_plans_at_same_cost_rates(self):
        with contextlib.redirect_stdout(io.StringIO()):
            report = compare_plans(self.scenario)
        time_plan, cost_plan = (report["plans"][key] for key in ("driving_time", "vehicle_cost"))
        self.assertEqual(time_plan["vehicles_serving_customers"], [1])
        self.assertEqual(cost_plan["vehicles_serving_customers"], [2])
        self.assertEqual((time_plan["vehicle_cost"], cost_plan["vehicle_cost"]), (150, 21))
        self.assertEqual(report["vehicle_cost_minus_driving_time"], {
            "distance_m": 3900, "driving_min": 6, "vehicle_cost": -129,
        })

    def test_requires_complete_vehicle_cost_inputs(self):
        del self.scenario["vehicles"][0]["fixed_cost"]
        with self.assertRaisesRegex(KeyError, "fixed_cost"):
            compare_plans(self.scenario)
