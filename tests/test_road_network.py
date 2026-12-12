import json
import unittest
from pathlib import Path

from src.road_network.matrix import build_matrix


class RoadNetworkTests(unittest.TestCase):
    def test_left_side_arrival(self):
        data = {
            "edges": [{"from": a, "to": b, "distance_m": 1, "duration_s": 1}
                      for a, b in ("es", "sw", "ws")],
            "coordinates": {"w": [135, 34], "s": [135.001, 34], "e": [135.002, 34]},
            "stop_nodes": ["e", "s"],
            "left_side_stops": {"s": [135.001, 34.0001]},
        }
        paths = build_matrix(data, include_paths=True)["paths"]
        self.assertEqual(paths[0][1], list("esws"))
        data["stop_approaches"] = {"s": ["e"]}
        self.assertIsNone(build_matrix(data)["duration_s"][0][1])
        data["left_side_stops"]["s"] = [135.001, 33.9999]
        self.assertEqual(build_matrix(data)["duration_s"][0][1], 1)
        data["left_side_stops"]["s"] = [135.001, 34]
        self.assertIsNone(build_matrix(data)["duration_s"][0][1])
        del data["coordinates"]["e"]
        with self.assertRaises(ValueError):
            build_matrix(data)

    def test_forbidden_sequence_distinguishes_approaches(self):
        scenario = {
            "edges": [{"from": a, "to": b, "distance_m": 1, "duration_s": 1}
                      for a, b in [("a", "b"), ("b", "c"), ("c", "d"),
                                   ("a", "x"), ("x", "b")]],
            "stop_nodes": ["a", "b", "d"],
            "forbidden_sequences": [["a", "b", "c", "d"]],
        }
        paths = build_matrix(scenario, include_paths=True)["paths"]
        self.assertEqual(paths[0][2], ["a", "x", "b", "c", "d"])
        self.assertEqual(paths[1][2], ["b", "c", "d"])

    def setUp(self):
        self.scenario = json.loads((Path(__file__).parent / "fixtures" / "road_network.json").read_text())

    def test_directed_matrix_uses_detour_for_prohibited_turn(self):
        result = build_matrix(self.scenario)
        self.assertEqual(result["distance_m"], [[0, 600], [400, 0]])
        self.assertEqual(result["duration_s"], [[0, 60], [40, 0]])
        self.assertEqual(result["unreachable_pairs"], [])

    def test_one_way_and_unreachable_pair(self):
        self.scenario["edges"].pop()
        result = build_matrix(self.scenario)
        self.assertIsNone(result["duration_s"][1][0])
        self.assertEqual(result["unreachable_pairs"], [[1, 0]])

    def test_turn_search_distinguishes_incoming_edges(self):
        self.scenario["edges"].extend([
            {"from": "west", "to": "approach", "distance_m": 40, "duration_s": 12},
            {"from": "approach", "to": "junction", "distance_m": 40, "duration_s": 12},
        ])
        self.assertEqual(build_matrix(self.scenario)["duration_s"][0][1], 39)

    def test_u_turn_can_be_required_to_approach_junction_again(self):
        self.scenario["edges"].append(
            {"from": "detour", "to": "junction", "distance_m": 50, "duration_s": 5},
        )
        self.assertEqual(build_matrix(self.scenario)["duration_s"][0][1], 60)
        self.scenario["ban_u_turns"] = False
        self.assertEqual(build_matrix(self.scenario)["duration_s"][0][1], 50)

    def test_stop_approach_rejects_shorter_wrong_direction(self):
        self.scenario["forbidden_turns"] = []
        self.assertEqual(build_matrix(self.scenario)["distance_m"][0][1], 250)
        self.scenario["stop_approaches"] = {"east": ["detour"]}
        result = build_matrix(self.scenario, include_paths=True)
        self.assertEqual(result["distance_m"], [[0, 600], [400, 0]])
        self.assertEqual(result["paths"][0][1], ["west", "junction", "detour", "east"])

    def test_stop_approach_requires_existing_incoming_edge(self):
        self.scenario["stop_approaches"] = {"east": ["west"]}
        with self.assertRaisesRegex(ValueError, "existing incoming edges"):
            build_matrix(self.scenario)
