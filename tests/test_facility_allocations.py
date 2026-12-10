import json
import tempfile
import unittest
from pathlib import Path

from src.FacLoca.export_allocations import allocation_layers, export_layers
from src.FacLoca.facility_location import solve_facility_location


class FacilityAllocationTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "fixtures" / "facility_scenario.json"
        self.scenario = json.loads(path.read_text(encoding="utf-8"))

    def test_geojson_layers_include_closed_sites_and_straight_allocations(self):
        result = solve_facility_location(self.scenario, "p-median")
        layers = allocation_layers(self.scenario, result)
        sites = layers["facilities.geojson"]["features"]
        self.assertEqual([site["properties"]["opened"] for site in sites], [False, True])
        points = layers["customers.geojson"]["features"]
        self.assertEqual([point["properties"]["facility_id"] for point in points], ["east", "east"])
        lines = layers["allocations.geojson"]["features"]
        self.assertEqual(lines[0]["geometry"], {
            "type": "LineString", "coordinates": [[135.52, 34.71], [135.48, 34.72]],
        })
        self.assertEqual(lines[0]["properties"]["geometry_source"], "straight_allocation")
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "result"
            export_layers(layers, destination)
            self.assertEqual(json.loads((destination / "allocations.geojson").read_text()), layers["allocations.geojson"])
            with self.assertRaisesRegex(ValueError, "new output directory"):
                export_layers(layers, destination)

    def test_invalid_coordinate_and_infeasible_solution_are_rejected(self):
        result = solve_facility_location(self.scenario, "capacitated")
        self.scenario["customers"][0]["lat"] = 91
        with self.assertRaisesRegex(ValueError, "WGS 84"):
            allocation_layers(self.scenario, result)
        with self.assertRaisesRegex(ValueError, "INFEASIBLE"):
            allocation_layers(self.scenario, {"status": "INFEASIBLE"})
