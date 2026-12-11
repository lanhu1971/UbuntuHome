"""Convert a small local OSM XML extract into an experimental road network."""

import argparse
from collections import Counter, defaultdict
import json
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
import xml.etree.ElementTree as ET

from .matrix import network_from_input


HIGHWAYS = set("""
motorway trunk primary secondary tertiary unclassified residential service living_street
motorway_link trunk_link primary_link secondary_link tertiary_link
""".split())


def tags(element):
    return {tag.attrib["k"]: tag.attrib["v"] for tag in element.findall("tag")}


def distance_m(first, second):
    lat1, lon1 = map(radians, first)
    lat2, lon2 = map(radians, second)
    chord = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return max(1, round(12_742_000 * asin(sqrt(min(1, chord)))))


def restriction_turn(properties, members, way_edges):
    if "except" in properties or any(key.startswith("restriction:") for key in properties):
        return None, "qualified_restriction"
    if (set(members) != {"from", "via", "to"}
            or any(len(members[role]) != 1 or members[role][0][0] != kind
                   for role, kind in (("from", "way"), ("via", "node"), ("to", "way")))):
        return None, "unsupported_members"
    restriction = properties.get("restriction", "")
    if not restriction.startswith(("no_", "only_")):
        return None, "unsupported_value"
    via = members["via"][0][1]
    incoming = {a for a, b in way_edges.get(members["from"][0][1], ()) if b == via}
    targets = {b for a, b in way_edges.get(members["to"][0][1], ()) if a == via}
    candidates = {(a, b) for a in incoming for b in targets
                  if restriction != "no_u_turn" or a == b}
    if not candidates:
        return None, "no_directed_match"
    if len(candidates) > 1:
        return None, "ambiguous_directed_match"
    previous, target = candidates.pop()
    return (previous, via, target), None


def convert(root, stops):
    coordinates = {n.attrib["id"]: (float(n.attrib["lat"]), float(n.attrib["lon"]))
                   for n in root.findall("node")}
    way_edges = {}
    edges = {}
    outgoing = defaultdict(set)
    stats = Counter()
    for way in root.findall("way"):
        properties = tags(way)
        access = next((properties[key] for key in ("motorcar", "motor_vehicle", "vehicle", "access")
                       if key in properties), "yes")
        if properties.get("highway") not in HIGHWAYS or access not in {"yes", "designated", "permissive"}:
            continue
        direction = properties.get("oneway", "yes" if (
            properties.get("junction") == "roundabout" or properties["highway"] == "motorway"
        ) else "no")
        if direction not in {"yes", "1", "true", "no", "0", "false", "-1"}:
            stats["unsupported_oneway_ways"] += 1
            continue
        nodes = [node.attrib["ref"] for node in way.findall("nd")]
        directed = set()
        for a, b in zip(nodes, nodes[1:]):
            if a == b or a not in coordinates or b not in coordinates:
                continue
            if direction != "-1":
                directed.add((a, b))
            if direction in {"-1", "no", "0", "false"}:
                directed.add((b, a))
        way_edges[way.attrib["id"]] = directed
        for a, b in sorted(directed):
            length = distance_m(coordinates[a], coordinates[b])
            edges[a, b] = {"from": a, "to": b, "distance_m": length,
                           "duration_s": max(1, round(length * 0.12))}
            outgoing[a].add(b)

    forbidden = set()
    skipped = Counter()
    for relation in root.findall("relation"):
        properties = tags(relation)
        if properties.get("type") != "restriction":
            continue
        members = defaultdict(list)
        for member in relation.findall("member"):
            members[member.attrib["role"]].append((member.attrib["type"], member.attrib["ref"]))
        turn, reason = restriction_turn(properties, members, way_edges)
        if reason:
            stats["skipped_restrictions"] += 1
            skipped[reason] += 1
            continue
        previous, via, target = turn
        blocked = {target} if properties["restriction"].startswith("no_") else outgoing[via] - {target}
        forbidden.update((previous, via, following) for following in blocked)
        stats["imported_restrictions"] += 1

    used_nodes = {node for edge in edges for node in edge}
    return {
        "edges": list(edges.values()),
        "coordinates": {node: [coordinates[node][1], coordinates[node][0]]
                        for node in sorted(used_nodes)},
        "forbidden_turns": [list(turn) for turn in sorted(forbidden)],
        "stop_nodes": stops,
        "attribution": "© OpenStreetMap contributors, ODbL (https://www.openstreetmap.org/copyright)",
        "import_stats": dict(stats),
        "skipped_restriction_reasons": dict(sorted(skipped.items())),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("extract", type=Path)
    parser.add_argument("stop_nodes", nargs="+")
    args = parser.parse_args()
    try:
        network = convert(ET.parse(args.extract).getroot(), args.stop_nodes)
        network_from_input(network)
    except (OSError, ET.ParseError, KeyError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(network, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
