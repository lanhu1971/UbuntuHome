"""Build distance and duration matrices from a directed network with turn restrictions."""

import argparse
from collections import defaultdict
from heapq import heappop, heappush
import json
from pathlib import Path


def road_point(point):
    if (not isinstance(point, list) or len(point) != 2
            or any(type(value) not in (int, float) for value in point)
            or not (-180 <= point[0] <= 180 and -90 <= point[1] <= 90)):
        raise ValueError("Expected [longitude, latitude] for left-side arrival")
    return point


def left_side_approaches(data, edges, nodes, approaches):
    locations = data.get("left_side_stops", {})
    if not isinstance(locations, dict):
        raise ValueError("left_side_stops must map road nodes to delivery points")
    if not locations:
        return
    coordinates = data.get("coordinates")
    if not isinstance(coordinates, dict):
        raise ValueError("Left-side arrivals require road coordinates")
    incoming = defaultdict(set)
    for origin, stop in edges:
        if stop in locations:
            incoming[stop].add(origin)
    for stop, location in locations.items():
        if stop not in nodes:
            raise ValueError(f"Unknown left-side stop: {stop}")
        x, y = road_point(coordinates.get(stop))
        px, py = road_point(location)
        permitted = set()
        for origin in approaches.get(stop, incoming[stop]):
            ox, oy = road_point(coordinates.get(origin))
            # Positive cross product places the delivery point left of travel.
            if (x - ox) * (py - y) - (y - oy) * (px - x) > 1e-15:
                permitted.add(origin)
        approaches[stop] = permitted


def network_from_input(data):
    adjacency = defaultdict(list)
    edges = set()
    nodes = set()
    for edge in data["edges"]:
        origin, destination = edge["from"], edge["to"]
        if any(not isinstance(node, str) or not node.strip() for node in (origin, destination)):
            raise ValueError("Road node IDs must be nonempty strings")
        if origin == destination or (origin, destination) in edges:
            raise ValueError("Road edges must be unique and connect distinct nodes")
        distance, duration = edge["distance_m"], edge["duration_s"]
        if any(type(value) is not int or value < 1 for value in (distance, duration)):
            raise ValueError("Road distance and duration must be positive integers")
        edges.add((origin, destination))
        nodes.update((origin, destination))
        adjacency[origin].append((destination, distance, duration))

    forbidden = set()
    for turn in data.get("forbidden_turns", []):
        if not isinstance(turn, list) or len(turn) != 3:
            raise ValueError("Each forbidden turn must contain three consecutive node IDs")
        previous, current, following = turn
        if (previous, current) not in edges or (current, following) not in edges:
            raise ValueError("A forbidden turn must reference two existing directed edges")
        forbidden.add((previous, current, following))

    sequences = set()
    for sequence in data.get("forbidden_sequences", []):
        if not isinstance(sequence, list) or len(sequence) < 4 or any(
            not isinstance(node, str) for node in sequence
        ):
            raise ValueError("Each forbidden sequence needs at least four consecutive node IDs")
        if any(edge not in edges for edge in zip(sequence, sequence[1:])):
            raise ValueError("A forbidden sequence must follow existing directed edges")
        sequences.add(tuple(sequence))

    stops = data["stop_nodes"]
    if not isinstance(stops, list) or not stops or any(node not in nodes for node in stops):
        raise ValueError("stop_nodes must be a nonempty list of road node IDs")
    ban_u_turns = data.get("ban_u_turns", False)
    if type(ban_u_turns) is not bool:
        raise ValueError("ban_u_turns must be a boolean")
    approaches = data.get("stop_approaches", {})
    if not isinstance(approaches, dict):
        raise ValueError("stop_approaches must map stop nodes to incoming nodes")
    for stop, incoming in approaches.items():
        if stop not in nodes or not isinstance(incoming, list) or not incoming:
            raise ValueError("Each restricted road node needs at least one permitted approach")
        if any(not isinstance(origin, str) or (origin, stop) not in edges for origin in incoming):
            raise ValueError(f"Permitted approaches for {stop} must reference existing incoming edges")
    permitted = {stop: set(incoming) for stop, incoming in approaches.items()}
    left_side_approaches(data, edges, nodes, permitted)
    return adjacency, forbidden, stops, ban_u_turns, permitted, sequences


def shortest_paths(start, targets, adjacency, forbidden, ban_u_turns, approaches,
                   sequences=(), *, include_paths=False):
    prefixes = {
        sequence[:length] for sequence in sequences for length in range(3, len(sequence))
    }
    # Keep the incoming edge plus any longer suffix that can begin a prohibited sequence.
    distances = {(start,): (0, 0)}
    parents = {}
    queue = [(0, 0, (start,))]
    remaining = set(targets)
    found = {}
    while queue and remaining:
        duration, distance, history = heappop(queue)
        current = history[-1]
        previous = history[-2] if len(history) > 1 else None
        if distances[history] != (duration, distance):
            continue
        valid_arrival = previous is None or current not in approaches or previous in approaches[current]
        if current in remaining and valid_arrival:
            found[current] = (duration, distance)
            if include_paths:
                path = [current]
                state = history
                while state in parents:
                    state = parents[state]
                    path.append(state[-1])
                found[current] += (list(reversed(path)),)
            remaining.remove(current)
        for following, edge_distance, edge_duration in adjacency[current]:
            if (ban_u_turns and previous == following) or (previous, current, following) in forbidden:
                continue
            extension = (*history, following)
            if (extension in sequences or any(extension[index:] in sequences
                                              for index in range(1, len(extension) - 3))):
                continue
            state = extension
            while len(state) > 2 and state not in prefixes:
                state = state[1:]
            cost = (duration + edge_duration, distance + edge_distance)
            if state not in distances or cost < distances[state]:
                distances[state] = cost
                if include_paths:
                    parents[state] = history
                heappush(queue, (*cost, state))
    return found


def build_matrix(data, *, include_paths=False):
    adjacency, forbidden, stops, ban_u_turns, approaches, sequences = network_from_input(data)
    results = {
        start: shortest_paths(start, stops, adjacency, forbidden, ban_u_turns, approaches,
                              sequences, include_paths=include_paths)
        for start in dict.fromkeys(stops)
    }
    result = {
        "stop_nodes": stops,
        "distance_m": [[results[start].get(end, (None, None))[1] for end in stops] for start in stops],
        "duration_s": [[results[start].get(end, (None, None))[0] for end in stops] for start in stops],
        "unreachable_pairs": [
            [i, j] for i, start in enumerate(stops) for j, end in enumerate(stops)
            if end not in results[start]
        ],
    }

    if include_paths:
        result["paths"] = [[results[start].get(end, (None, None, None))[2] for end in stops] for start in stops]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("network", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.network.read_text(encoding="utf-8"))
        result = build_matrix(data)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["unreachable_pairs"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
