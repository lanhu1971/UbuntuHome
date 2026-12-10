import json
import unittest
from pathlib import Path

from src.FacLoca.scm_solver_examples import shipment_profit, two_echelon_network


class ScmSolverExampleTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "fixtures" / "two_echelon_scenario.json"
        self.scenario = json.loads(path.read_text(encoding="utf-8"))

    def test_reference_profit_lp(self):
        result = shipment_profit()
        self.assertEqual(result["status"], "OPTIMAL")
        self.assertAlmostEqual(result["store_a"], 30)
        self.assertAlmostEqual(result["store_b"], 20)
        self.assertAlmostEqual(result["profit"], 7200)

    def test_network_keeps_closed_sites_idle_and_splits_customer_demand(self):
        result = two_echelon_network(self.scenario)
        self.assertEqual(result["status"], "OPTIMAL")
        self.assertEqual(result["open_factories"], ["f1", "f2"])
        self.assertEqual(result["closed_factories"], ["f3"])
        self.assertEqual(result["open_distribution_centers"], ["dc1", "dc2"])
        self.assertEqual(result["closed_distribution_centers"], ["dc3"])
        self.assertAlmostEqual(result["total_cost"], 51)
        self.assertEqual(result["costs"], {
            "factory_fixed": 22, "dc_fixed": 7, "inbound_transport": 10, "outbound_transport": 12,
        })
        self.assertAlmostEqual(sum(row["quantity"] for row in result["outbound"]
                                   if row["customer_id"] == "a"), 7)
        self.assertEqual({row["dc_id"] for row in result["outbound"] if row["customer_id"] == "a"},
                         {"dc1", "dc2"})

    def test_infeasible_when_factory_capacity_is_too_small(self):
        for factory in self.scenario["factories"]:
            factory["capacity"] = 2
        self.assertEqual(two_echelon_network(self.scenario), {"status": "INFEASIBLE"})
