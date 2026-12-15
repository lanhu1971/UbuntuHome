import json
import unittest
from pathlib import Path

from src.web.__main__ import dashboard, demo, demo_network
from src.web.additions import available_points, prepare_run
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

class AdditionTests(unittest.TestCase):
    def setUp(self):
        self.network = demo_network()
        self.data, self.geometry = demo(extra_depots=True, network=self.network)
        self.points = available_points(self.data, self.network)
        self.request = inputs(self.data)
        self.depot = dict(kind="depot", name="New DC", road="0-0", start=480, end=1020)
        self.vehicle = dict(kind="vehicle", name="New truck")
        self.stop = dict(kind="stop", name="New shop", road="0-1", start=510, end=900)

    def prepare(self):
        return prepare_run(self.data, self.geometry, self.network, self.points, self.request)

    def test_added_entities_and_repeat(self):
        self.assertEqual(len(self.points), 120)
        self.request["additions"] = [self.depot, self.vehicle, self.stop]
        self.request["vehicles"].append(dict(capacity=25, fixed_cost=100,
                                             cost_per_driving_minute=10,
                                             start_depot_id=16, end_depot_id=16))
        self.request["nodes"].append(dict(selected=True, demand=21, service_time=3,
                                          tw_start=510, tw_end=900))
        for row in self.request["nodes"][:-1]:
            row["selected"] = False
        data, geometry, form = self.prepare()
        self.assertEqual([n["id"] for n in data["nodes"]], [1, 16, 17])
        self.assertEqual(data["distance_m"][1][2], 550)
        self.assertEqual(data["duration_s"][1][2], 150)
        self.assertEqual(geometry[1][2], [self.points["0-0"], self.points["0-1"]])
        self.assertEqual(form["vehicles"][-1]["start_depot_id"], 16)
        self.assertEqual(form["additions"], self.request["additions"])
        self.assertEqual((len(self.data["nodes"]), len(self.data["vehicles"])), (15, 4))
        self.assertEqual(self.prepare(), (data, geometry, form))

    def test_reject_invalid_additions(self):
        for items in ([self.depot, self.stop | {"road": "0-0"}],
                      [self.stop | {"road": "7-4"}], [self.stop | {"road": "unknown"}],
                      [self.depot | {"start": 1200}], [self.vehicle | {"name": " "}],
                      [self.vehicle, self.vehicle], [self.vehicle | {"id": 1}]):
            self.request["additions"] = items
            with self.subTest(items=items), self.assertRaisesRegex(ValueError, "Invalid (location|name)|Duplicate"):
                self.prepare()

    def test_matrix_only_vehicle(self):
        path = Path(__file__).parent / "fixtures" / "delivery_objective_comparison.json"
        data = json.loads(path.read_text())
        request = inputs(data)
        request["additions"] = [self.vehicle]
        request["vehicles"].append(request["vehicles"][0].copy())
        updated, roads, form = prepare_run(data, None, None, {}, request)
        self.assertIsNone(roads)
        self.assertEqual(updated["vehicles"][-1]["name"], "New truck")
        self.assertEqual(form["points"], {})
        request["additions"].append(self.stop)
        with self.assertRaises(ValueError):
            prepare_run(data, None, None, {}, request)

    def test_change_depot_and_stop_locations(self):
        self.points = available_points(self.data, self.network, include_used=True)
        self.request["locations"] = [
            dict(id=1, address="Depot address", road="0-0"),
            dict(id=2, address="Customer address", road="0-1"),
        ]
        data, geometry, form = self.prepare()
        self.assertEqual(data["distance_m"][0][1], 550)
        self.assertEqual(data["duration_s"][0][1], 150)
        self.assertEqual(geometry[0][1], [self.points["0-0"], self.points["0-1"]])
        self.assertEqual(form["depots"][0]["address"], "Depot address")
        self.assertEqual(form["nodes"][0]["road"], "0-1")
        self.assertEqual(self.data["nodes"][0]["road_node_id"], "7-4")
        self.assertNotIn("address", self.data["nodes"][0])

    def test_address_only_without_network(self):
        path = Path(__file__).parent / "fixtures" / "delivery_objective_comparison.json"
        data = json.loads(path.read_text())
        edits = inputs(data)
        edits["locations"] = [dict(id=3, address="New address", road=None)]
        updated, _, form = prepare_run(data, None, None, {}, edits)
        self.assertEqual(updated["distance_m"], data["distance_m"])
        self.assertEqual(form["nodes"][0]["address"], "New address")
        edits["locations"][0]["road"] = "0-0"
        with self.assertRaises(ValueError):
            prepare_run(data, None, None, {}, edits)

    def test_reject_invalid_moves(self):
        self.points = available_points(self.data, self.network, include_used=True)
        change = dict(id=2, address="Example", road="0-0")
        for edits in ([change, change], [change | {"road": "7-4"}],
                      [change | {"road": "unknown"}], [change | {"address": "a"*241}],
                      [change | {"id": 99}], [change | {"lat": 0}]):
            self.request["locations"] = edits
            with self.subTest(edits=edits), self.assertRaises(ValueError):
                self.prepare()
