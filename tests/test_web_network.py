import unittest

from src.web.__main__ import network_example, recalculate_network


class NetworkInputTests(unittest.TestCase):
    def setUp(self):
        self.base = network_example()["input"]
        self.edits = {
            group: [{"capacity": site.get("capacity"), "fixed_shipment": None}
                    for site in self.base[group]]
            for group in ("factories", "distribution_centers")
        }
        self.edits["customers"] = [{"demand": c["demand"]} for c in self.base["customers"]]

    def solve(self):
        return recalculate_network(self.base, self.edits)["result"]

    def test_fixed_shipments_and_changed_demand(self):
        self.edits["factories"][0]["fixed_shipment"] = 4
        self.edits["distribution_centers"][0]["fixed_shipment"] = 3
        self.edits["customers"][0]["demand"] = 6
        result = self.solve()
        self.assertEqual(result["status"], "OPTIMAL")
        self.assertAlmostEqual(result["total_cost"], 61)
        for side, key, name, expected in [
            ("inbound", "factory_id", "f1", 4), ("inbound", "dc_id", "dc1", 3),
            ("outbound", "dc_id", "dc1", 3), ("outbound", "customer_id", "a", 6),
        ]:
            self.assertAlmostEqual(sum(l["quantity"] for l in result[side] if l[key] == name), expected)
        self.assertEqual(self.base["customers"][0]["demand"], 7)
        self.assertNotIn("fixed_shipment", self.base["factories"][0])

    def test_zero_and_fractional_quantities(self):
        self.edits["distribution_centers"][0]["fixed_shipment"] = 0
        self.edits["factories"][0]["capacity"] = 3.5
        self.edits["factories"][0]["fixed_shipment"] = 3.5
        self.edits["customers"][1]["demand"] = 0
        result = self.solve()
        self.assertEqual(result["status"], "OPTIMAL")
        self.assertFalse(any(l["dc_id"] == "dc1" for l in result["outbound"]))
        self.assertAlmostEqual(sum(l["quantity"] for l in result["inbound"] if l["factory_id"] == "f1"), 3.5)

    def test_conflict_and_restore(self):
        for group in ("factories", "distribution_centers"):
            row = self.edits[group][0]
            row["fixed_shipment"] = 7
            self.assertEqual(self.solve(), {"status": "INFEASIBLE"})
            row["fixed_shipment"] = None
        self.assertAlmostEqual(self.solve()["total_cost"], 51)

    def test_reject_invalid_values_and_cost_changes(self):
        for value in (None, -1, True, float("nan"), "6"):
            self.edits["customers"][0]["demand"] = value
            with self.assertRaises(ValueError):
                self.solve()
        self.edits["customers"] = [{"demand": 0}, {"demand": 0}]
        with self.assertRaises(ValueError):
            self.solve()
        self.edits["customers"][0]["demand"] = 7
        self.edits["factories"][0]["fixed_cost"] = 0
        with self.assertRaises(ValueError):
            self.solve()
