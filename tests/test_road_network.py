import json
import unittest
from pathlib import Path

from src.road_network.matrix import build_matrix


class RoadNetworkTests(unittest.TestCase):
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
