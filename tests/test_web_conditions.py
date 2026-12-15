import json
import unittest
from pathlib import Path

from src.web.__main__ import dashboard, demo
from src.web.conditions import (
    NODE_FIELDS, VEHICLE_FIELDS, NoPlanFound, apply_conditions, conditions,
)


def inputs(data):
    form = conditions(data)
    return {
        "nodes": [{k: n[k] for k in (*NODE_FIELDS, "selected")} for n in form["nodes"]],
        "vehicles": [{k: v[k] for k in VEHICLE_FIELDS} for v in form["vehicles"]],
    }


class ConditionTests(unittest.TestCase):
    def setUp(self):
        self.data, self.geometry = demo()
        self.edits = inputs(self.data)

    def test_switch_depot_preserves_customers_and_roads(self):
        data, geometry = demo(extra_depots=True)
        edits = inputs(data)
        for vehicle in edits["vehicles"]:
            vehicle.update(start_depot_id=14, end_depot_id=14)
        updated, roads, form = apply_conditions(data, edits, geometry)
        self.assertEqual(updated["depot_ids"], [14])
        self.assertEqual([n["id"] for n in updated["nodes"]], list(range(2, 15)))
        self.assertEqual(roads[-1][0], geometry[13][1])
        self.assertEqual(updated["duration_s"][0][-1], data["duration_s"][1][13])
        self.assertEqual([d["id"] for d in form["depots"]], [1, 14, 15])
        self.assertEqual(len(form["nodes"]), 12)
        self.assertEqual(form["vehicles"][0]["start_depot_id"], 14)
        self.assertEqual(data["vehicles"][0]["start_depot_id"], 1)

    def test_different_return_depot_in_both_plans(self):
        path = Path(__file__).parent / "fixtures" / "delivery_objective_comparison.json"
        data = json.loads(path.read_text())
        edits = inputs(data)
        edits["vehicles"][0].update(start_depot_id=2, end_depot_id=1)
        updated, _, form = apply_conditions(data, edits)
        html = dashboard(updated, editor_data=form).decode()
        payload = json.loads(html.split('type="application/json">')[1].split("</script>")[0])
        for result in payload["plans"]:
            first, second = result["plan"]["routes"]
            for route, end in ((first, 1), (second, 2)):
                self.assertEqual(route["stops"][0]["node_id"], 2)
                self.assertEqual(route["stops"][-1]["node_id"], end)

    def test_reject_non_depot_endpoint(self):
        for value in (2, 999, True, "1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.edits["vehicles"][0]["end_depot_id"] = value
                apply_conditions(self.data, self.edits)

    def test_reindex_and_restore(self):
        self.data["forbidden_arcs"] = [[0, 2], [1, 3], [3, 0]]
        self.edits["nodes"][0]["selected"] = False
        self.edits["vehicles"][0]["capacity"] = 6
        scenario, roads, form = apply_conditions(self.data, self.edits, self.geometry)
        self.assertEqual(scenario["forbidden_arcs"], [[0, 1], [2, 0]])
        self.assertEqual(roads[1][2], self.geometry[2][3])
        for key in ("distance_m", "duration_s"):
            self.assertEqual(scenario[key][2][0], self.data[key][3][0])
        self.assertFalse(form["nodes"][0]["selected"])
        self.assertEqual(len(form["nodes"]), 12)
        self.assertEqual(scenario["vehicles"][0]["capacity"], 6)
        self.assertEqual(self.data["vehicles"][0]["capacity"], 10)
        self.edits["nodes"][0]["selected"] = True
        restored, _, _ = apply_conditions(self.data, self.edits)
        self.assertEqual(restored["nodes"], self.data["nodes"])

    def test_invalid_edits(self):
        for change in ({"tw_start": 800}, {"selected": 1}, {"demand": -1},
                       {"service_time": False}, {"id": 8}, {"lon": 0}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                edits = inputs(self.data)
                edits["nodes"][0].update(change)
                apply_conditions(self.data, edits)
        for node in self.edits["nodes"]:
            node["selected"] = False
        with self.assertRaises(ValueError):
            apply_conditions(self.data, self.edits)
        self.edits["nodes"][0].update(selected=True, tw_start=1200, tw_end=1300)
        with self.assertRaises(NoPlanFound):
            apply_conditions(self.data, self.edits)

    def test_pair_selection(self):
        self.data["pickup_deliveries"] = [{"pickup_id": 2, "delivery_id": 3, "quantity": 1}]
        for node in self.data["nodes"][1:3]:
            node["demand"] = 0
        edits = inputs(self.data)
        edits["nodes"][0]["selected"] = False
        with self.assertRaises(ValueError):
            apply_conditions(self.data, edits)
        edits["nodes"][1]["selected"] = False
        updated, _, _ = apply_conditions(self.data, edits)
        self.assertEqual(updated["pickup_deliveries"], [])

    def test_capacity_changes_both_plans(self):
        path = Path(__file__).parent / "fixtures" / "delivery_objective_comparison.json"
        data = json.loads(path.read_text())
        edits = inputs(data)
        self.assertEqual(len(edits["nodes"]), 1)
        edits["vehicles"][0]["capacity"] = 1
        edits["nodes"][0].update(demand=4, service_time=7)
        updated, _, form = apply_conditions(data, edits)
        html = dashboard(updated, editor_data=form).decode()
        payload = json.loads(html.split('type="application/json">')[1].split("</script>")[0])
        self.assertEqual(payload["conditions"], form)
        self.assertEqual(len(payload["plans"]), 2)
        for result in payload["plans"]:
            near, far = result["plan"]["routes"]
            self.assertEqual((near["capacity"], near["load"], far["load"]), (1, 0, 4))
            stop = far["stops"][1]
            self.assertEqual(stop["end_min"] - stop["start_min"], 7)
