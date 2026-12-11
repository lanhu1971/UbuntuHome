import unittest
import xml.etree.ElementTree as ET

from src.road_network.matrix import build_matrix
from src.road_network.osm_pilot import convert


class OsmPilotTests(unittest.TestCase):
    def test_reverse_oneway_and_node_turn_restriction(self):
        root = ET.fromstring("""
        <osm>
          <node id="1" lat="34" lon="135"/>
          <node id="2" lat="34" lon="135.001"/>
          <node id="3" lat="34.001" lon="135.001"/>
          <way id="10">
            <nd ref="2"/><nd ref="1"/>
            <tag k="highway" v="residential"/><tag k="oneway" v="-1"/>
          </way>
          <way id="11">
            <nd ref="2"/><nd ref="3"/>
            <tag k="highway" v="residential"/>
          </way>
          <relation id="20">
            <member type="way" ref="10" role="from"/>
            <member type="node" ref="2" role="via"/>
            <member type="way" ref="11" role="to"/>
            <tag k="type" v="restriction"/><tag k="restriction" v="no_left_turn"/>
          </relation>
        </osm>
        """)
        network = convert(root, ["1", "2", "3"])
        self.assertEqual(network["coordinates"]["2"], [135.001, 34.0])
        self.assertEqual(network["forbidden_turns"], [["1", "2", "3"]])
        paths = build_matrix(network, include_paths=True)["paths"]
        self.assertEqual(paths[0][1], ["1", "2"])
        self.assertIsNone(paths[1][0])
        self.assertIsNone(paths[0][2])
