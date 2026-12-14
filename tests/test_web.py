import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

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
        for record in data["plans"]:
            for route, kml in zip(record["plan"]["routes"], record["kml"], strict=True):
                xml = ET.fromstring(kml)
                names = xml.findall(".//{*}Point/../{*}name")
                self.assertEqual(len(names), len(route["stops"]))
                self.assertTrue(all(route["name"] in n.text for n in names))
                for index, point in enumerate(names):
                    prefix = "D · " if index in (0, len(names)-1) else f"{index}．"
                    self.assertTrue(point.text.startswith(prefix + route["stops"][index]["name"]))
        self.assertEqual(sum(cost["costs"]), cost["plan"]["total_vehicle_cost"])
        self.assertGreater(sum(time["costs"]), sum(cost["costs"]))
        self.assertIn(name, [s["name"] for r in time["plan"]["routes"] for s in r["stops"]])


class FacilityDashboardTests(unittest.TestCase):
    def test_demo_assignments(self):
        from src.web.facilities import alternatives

        data = alternatives()
        result = data["capacitated"]
        self.assertEqual((result["status"], result["total_cost"]), ("OPTIMAL", 887))
        self.assertEqual(len(result["assignments"]), 12)
        self.assertTrue(all(f["assigned_demand"] <= f["capacity"] for f in result["facilities"]))
        self.assertEqual([r["total_cost"] for r in data["median"]], [723, 567, 465, 441, 441])

    def test_custom_scenario_and_infeasibility(self):
        from src.web.facilities import alternatives

        data = json.loads((Path(__file__).parent / "fixtures" / "facility_scenario.json").read_text())
        result = alternatives(data)
        self.assertEqual(result["capacitated"]["total_cost"], 20)
        self.assertEqual(result["median"][0]["total_cost"], 26)
        for site in data["facilities"]:
            site["capacity"] = 0
        self.assertEqual(alternatives(data)["capacitated"]["status"], "INFEASIBLE")
        del data["customers"][0]["lon"]
        with self.assertRaisesRegex(ValueError, "coordinate"):
            alternatives(data)


class NetworkDashboardTests(unittest.TestCase):
    def test_reference_flows(self):
        from src.web.__main__ import network_example

        data = network_example()
        result = data["result"]
        self.assertTrue(data["sample"])
        self.assertEqual(result["status"], "OPTIMAL")
        self.assertAlmostEqual(result["total_cost"], 51)
        for dc in result["open_distribution_centers"]:
            totals = [sum(x["quantity"] for x in result[key] if x["dc_id"] == dc)
                      for key in ("inbound", "outbound")]
            self.assertAlmostEqual(*totals)

    def test_custom_infeasible_network(self):
        from src.web.__main__ import network_example

        data = network_example()["input"]
        for factory in data["factories"]:
            factory["capacity"] = 1
        model = network_example(data)
        self.assertFalse(model["sample"])
        self.assertEqual(model["result"], {"status": "INFEASIBLE"})
