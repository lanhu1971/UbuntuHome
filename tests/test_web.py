import json
from pathlib import Path
import unittest

from src.web.__main__ import dashboard, demo


class DashboardTests(unittest.TestCase):
    def test_demo_geometry(self):
        data, geometry = demo()
        self.assertEqual(len(data["nodes"]), 13)
        self.assertEqual(len(data["vehicles"]), 4)
        self.assertEqual(data["forbidden_arcs"], [])
        for index, node in enumerate(data["nodes"]):
            self.assertEqual(geometry[0][index][-1], [node["lon"], node["lat"]])

    def test_embedded_plans(self):
        path = Path(__file__).parent / "fixtures" / "delivery_objective_comparison.json"
        scenario = json.loads(path.read_text())
        name = "</script><script>alert(1)</script>"
        scenario["nodes"][2]["name"] = name
        html = dashboard(scenario).decode()
        self.assertNotIn(name, html)
        data = json.loads(html.split('type="application/json">')[1].split("</script>")[0])
        self.assertFalse(data["sample"])
        time, cost = data["plans"]
        self.assertEqual(sum(cost["costs"]), cost["plan"]["total_vehicle_cost"])
        self.assertGreater(sum(time["costs"]), sum(cost["costs"]))
        self.assertIn(name, [s["name"] for r in time["plan"]["routes"] for s in r["stops"]])
