"""Regression tests using local fixtures and an optional isolated PostgreSQL DB."""

import contextlib
import copy
import io
import json
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from sqlalchemy import create_engine, text

from src.delivery.delivery_plan import build_plan, export_plan, geojson_layers, load_plan, store_plan


FIXTURE = Path(__file__).parent / "fixtures" / "delivery_scenario.json"
TEST_DB = os.environ.get("SCM_TEST_DATABASE_URL")


class DeliveryPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario = json.loads(FIXTURE.read_text(encoding="utf-8"))
        with contextlib.redirect_stdout(io.StringIO()):
            cls.plan = build_plan(cls.scenario)

    def test_capacity_time_windows_and_totals(self):
        active, reserve = self.plan["routes"]
        self.assertEqual([stop["node_id"] for stop in active["stops"]], [1, 2, 3, 1])
        self.assertEqual((active["load"], active["distance_m"], active["driving_min"]), (4, 9500, 20))
        self.assertEqual((reserve["load"], reserve["distance_m"], reserve["driving_min"]), (0, 0, 0))
        self.assertTrue(any(stop["wait_min"] for stop in active["stops"]))
        for previous, stop, duration_min in zip(active["stops"][:-1], active["stops"][1:], (5, 7, 8), strict=True):
            node = self.scenario["nodes"][stop["node_id"] - 1]
            self.assertEqual(stop["arrival_min"], previous["end_min"] + duration_min)
            self.assertEqual(stop["wait_min"], stop["start_min"] - stop["arrival_min"])
            self.assertGreaterEqual(stop["wait_min"], 0)
            self.assertEqual(stop["end_min"] - stop["start_min"], node["service_time"])
            self.assertLessEqual(node["tw_start"], stop["start_min"])
            self.assertLessEqual(stop["start_min"], node["tw_end"])

    def test_infeasible_scenario(self):
        scenario = copy.deepcopy(self.scenario)
        scenario["vehicles"][0]["capacity"] = 1
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "No feasible"):
            build_plan(scenario)

    def test_malformed_and_nonindependent_inputs(self):
        for change in ({"input_source": "google"}, {"duration_s": [[0]]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                build_plan(self.scenario | change)

    def test_export_renders_report_and_qgis_layers(self):
        plan = copy.deepcopy(self.plan)
        plan["routes"][0]["stops"][1]["name"] = '顧客 <script> & "A"'
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "plan"
            export_plan(plan, output)
            self.assertEqual(json.loads((output / "plan.json").read_text()), plan)
            kml = ET.parse(output / "delivery.kml")
            self.assertEqual(len(kml.findall(".//{*}Point")), 6)
            self.assertEqual(len(kml.findall(".//{*}LineString")), 3)
            self.assertIn('顧客 <script> & "A"', kml.findall(".//{*}Placemark/{*}name")[1].text)
            self.assertEqual(kml.find(".//{*}LineString/../{*}description").text, "straight_segment")
            report = (output / "report.html").read_text()
            for label in ("訪問順マップ", "ガントチャート", "車両別配送スケジュール", "9.50 km", "100.0%"):
                self.assertIn(label, report)
            self.assertIn("&lt;script&gt; &amp; &quot;A&quot;", report)
            self.assertNotIn("<script> &", report)
            for name, collection in zip(("stops", "routes"), geojson_layers(plan), strict=True):
                self.assertEqual(json.loads((output / f"{name}.geojson").read_text()), collection)
            points, routes = geojson_layers(plan)
            self.assertEqual(len(points["features"]), 6)
            self.assertEqual(len(routes["features"]), 3)
            self.assertEqual(points["features"][0]["geometry"]["coordinates"], [135.5, 34.7])
            self.assertEqual(routes["features"][0]["properties"]["to_sequence"], 1)
            with self.assertRaisesRegex(ValueError, "new output directory"):
                export_plan(plan, output)

    @unittest.skipUnless(TEST_DB, "requires a migrated disposable PostgreSQL DB")
    def test_postgres_roundtrip_repeated_save_and_rollback(self):
        engine = create_engine(TEST_DB)
        self.addCleanup(engine.dispose)
        store_plan(engine, self.plan)
        store_plan(engine, self.plan)
        invalid = self.plan | {"plan_id": "381dfac5-0d72-42f0-a1ff-62f1d8cc1dc2"}
        with self.assertRaises(ValueError):
            store_plan(engine, self.plan | {"solution_status": "changed"})
        from sqlalchemy.exc import IntegrityError
        with self.assertRaises(IntegrityError):
            store_plan(engine, invalid | {"schema_version": 2})
        with engine.connect() as connection:
            self.assertEqual(load_plan(connection, self.plan["plan_id"]), self.plan)
            count = connection.execute(text("SELECT count(*) FROM public.delivery_plans")).scalar_one()
            self.assertEqual(count, 1)
