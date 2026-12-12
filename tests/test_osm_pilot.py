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
          <relation id="21">
            <member type="way" ref="11" role="from"/>
            <member type="node" ref="2" role="via"/>
            <member type="way" ref="10" role="to"/>
            <tag k="type" v="restriction"/><tag k="restriction" v="no_right_turn"/>
          </relation>
          <relation id="22">
            <member type="way" ref="10" role="from"/>
            <member type="way" ref="11" role="via"/>
            <member type="way" ref="10" role="to"/>
            <tag k="type" v="restriction"/><tag k="restriction" v="no_u_turn"/>
          </relation>
        </osm>
        """)
        network = convert(root, ["1", "2", "3"])
        self.assertEqual(network["coordinates"]["2"], [135.001, 34.0])
        self.assertEqual(network["forbidden_turns"], [["1", "2", "3"]])
        self.assertEqual(network["import_stats"]["skipped_restrictions"], 2)
        self.assertEqual(network["skipped_restriction_reasons"], {
            "no_directed_match": 2,
        })
        paths = build_matrix(network, include_paths=True)["paths"]
        self.assertEqual(paths[0][1], ["1", "2"])
        self.assertIsNone(paths[1][0])
        self.assertIsNone(paths[0][2])

    def test_ordered_via_ways(self):
        root = ET.fromstring("""
        <osm>
          <relation id="20">
            <member type="way" ref="a" role="from"/>
            <member type="way" ref="b" role="via"/>
            <member type="way" ref="c" role="via"/>
            <member type="way" ref="d" role="to"/>
            <tag k="type" v="restriction"/><tag k="restriction" v="no_left_turn"/>
          </relation>
        </osm>
        """)
        for node in "123456":
            ET.SubElement(root, "node", id=node, lat="34", lon="135.00" + node)
        for ref, nodes in zip("abcd", ("12", "432", "45", "56")):
            way = ET.SubElement(root, "way", id=ref)
            for node in nodes:
                ET.SubElement(way, "nd", ref=node)
            ET.SubElement(way, "tag", k="highway", v="residential")
            ET.SubElement(way, "tag", k="oneway", v="-1" if ref == "b" else "yes")
        network = convert(root, ["1", "2", "6"])
        self.assertEqual(network["forbidden_sequences"], [list("123456")])
        paths = build_matrix(network, include_paths=True)["paths"]
        self.assertIsNone(paths[0][2])
        self.assertEqual(paths[1][2], list("23456"))

        root.find("./way[@id='b']/tag[@k='oneway']").set("v", "yes")
        network = convert(root, ["1", "6"])
        self.assertEqual(network["forbidden_sequences"], [])
        self.assertEqual(network["skipped_restriction_reasons"], {"no_directed_match": 1})

        root.find("./way[@id='b']/tag[@k='oneway']").set("v", "-1")
        incoming = root.find("./way[@id='a']")
        ET.SubElement(incoming, "nd", ref="3")
        incoming.find("tag[@k='oneway']").set("v", "no")
        network = convert(root, ["1", "6"])
        self.assertEqual(network["forbidden_sequences"], [])
        self.assertEqual(network["skipped_restriction_reasons"], {"ambiguous_directed_match": 1})

    def test_only_via_way_limits_each_exit_for_matching_approach(self):
        root = ET.Element("osm")
        for node in "12345678":
            ET.SubElement(root, "node", id=node, lat="34", lon="135.00" + node)
        for nodes in ("12", "234", "45", "26", "37", "48"):
            way = ET.SubElement(root, "way", id=nodes)
            for node in nodes:
                ET.SubElement(way, "nd", ref=node)
            ET.SubElement(way, "tag", k="highway", v="residential")
            ET.SubElement(way, "tag", k="oneway", v="yes")
        relation = ET.SubElement(root, "relation")
        for role, ref in zip(("from", "via", "to"), ("12", "234", "45")):
            ET.SubElement(relation, "member", type="way", role=role, ref=ref)
        ET.SubElement(relation, "tag", k="type", v="restriction")
        ET.SubElement(relation, "tag", k="restriction", v="only_straight_on")
        network = convert(root, list("125678"))
        self.assertEqual(network["forbidden_turns"], [list("126")])
        self.assertEqual(network["forbidden_sequences"], [list("12348"), list("1237")])
        paths = build_matrix(network, include_paths=True)["paths"]
        self.assertEqual(paths[0][2:], [list("12345"), None, None, None])
        self.assertEqual(paths[1][3:], [list("26"), list("237"), list("2348")])

        # Another allowed exit must not cancel the first.
        alternate = ET.fromstring(ET.tostring(relation))
        alternate.find("member[@role='to']").set("ref", "48")
        root.append(alternate)
        network = convert(root, list("158"))
        paths = build_matrix(network, include_paths=True)["paths"]
        self.assertEqual(paths[0][1:], [list("12345"), list("12348")])

    def test_u_turn_between_distinct_one_way_roads(self):
        root = ET.fromstring("""
        <osm>
          <node id="1" lat="34" lon="135"/>
          <node id="2" lat="34" lon="135.001"/>
          <node id="3" lat="34.0001" lon="135"/>
          <way id="a"><nd ref="1"/><nd ref="2"/>
            <tag k="highway" v="primary"/><tag k="oneway" v="yes"/></way>
          <way id="b"><nd ref="2"/><nd ref="3"/>
            <tag k="highway" v="primary"/><tag k="oneway" v="yes"/></way>
          <relation>
            <member type="way" ref="a" role="from"/>
            <member type="node" ref="2" role="via"/>
            <member type="way" ref="b" role="to"/>
            <tag k="type" v="restriction"/><tag k="restriction" v="no_u_turn"/>
          </relation>
        </osm>
        """)
        network = convert(root, ["1", "3"])
        self.assertEqual(network["forbidden_turns"], [list("123")])
        self.assertIsNone(build_matrix(network)["duration_s"][0][1])
