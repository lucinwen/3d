"""Evaluate a synthetic level's progression, clearance, and planar visibility."""

import argparse
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
import json
from math import isfinite
from pathlib import Path


@dataclass(frozen=True)
class Agent:
    radius_m: float
    margin_m: float
    height_m: float


@dataclass(frozen=True)
class Portal:
    start: str
    end: str
    distance_m: float
    clear_width_m: float
    clear_height_m: float
    requires_key: bool = False


ZONES = {"Entry", "Hub", "Cache", "Bridge", "Arena", "Exit"}
PORTALS = (
    Portal("Entry", "Hub", 2, 2.6, 2.6), Portal("Hub", "Entry", 2, 2.6, 2.6),
    Portal("Hub", "Cache", 4, 1.2, 2.4), Portal("Cache", "Hub", 4, 1.2, 2.4),
    Portal("Hub", "Bridge", 3, 2.3, 2.6), Portal("Bridge", "Hub", 3, 2.3, 2.6),
    Portal("Bridge", "Arena", 5, 1.2, 2.6, True), Portal("Arena", "Exit", 4, 2.4, 2.8),
)
STANDARD = Agent(.45, .10, 1.8)
WIDE = Agent(.70, .10, 1.8)


def shortest_route(zones, portals, initial, target, key_zone, agent, *, can_collect_key=True):
    profile = (agent.radius_m, agent.margin_m, agent.height_m)
    if (not all(isfinite(value) for value in profile) or min(profile) < 0
            or agent.height_m == 0 or not {initial, target, key_zone} <= zones):
        raise ValueError("invalid profile or query endpoints")
    neighbors = {zone: [] for zone in zones}
    for portal in portals:
        dimensions = (portal.distance_m, portal.clear_width_m, portal.clear_height_m)
        if not all(isfinite(value) and value > 0 for value in dimensions):
            raise ValueError("portal distance and clearances must be finite positive values")
        if {portal.start, portal.end} - zones:
            raise ValueError("portal refers to unknown zone")
        neighbors[portal.start].append(portal)
    initial_state = (initial, can_collect_key and initial == key_zone)
    distance = {initial_state: 0.0}
    parent = {}
    serial = count()
    queue = [(0.0, next(serial), initial_state)]
    required_width = 2 * (agent.radius_m + agent.margin_m)
    while queue:
        length, _, state = heappop(queue)
        zone, has_key = state
        if distance[state] != length:
            continue
        if zone == target:
            sequence = [state]
            while sequence[-1] in parent:
                sequence.append(parent[sequence[-1]])
            return {"distance_m": length, "route": [item[0] for item in reversed(sequence)]}
        for portal in neighbors[zone]:
            if (portal.clear_width_m < required_width or portal.clear_height_m < agent.height_m
                    or (portal.requires_key and not has_key)):
                continue
            updated = (portal.end, has_key or (can_collect_key and portal.end == key_zone))
            cost = length + portal.distance_m
            if cost < distance.get(updated, float("inf")):
                distance[updated] = cost
                parent[updated] = state
                heappush(queue, (cost, next(serial), updated))
    return {"distance_m": None, "route": None}


def covers_segment(start, end, rectangle):
    """Slab intersection in the synthetic XY plane; touching counts as occlusion."""
    xmin, ymin, xmax, ymax = rectangle
    if xmin > xmax or ymin > ymax or not all(isfinite(value) for value in (*start, *end, *rectangle)):
        raise ValueError("invalid finite rectangle or sample")
    low, high = 0.0, 1.0
    for origin, finish, minimum, maximum in zip(start, end, (xmin, ymin), (xmax, ymax)):
        step = finish - origin
        if step == 0:
            if not minimum <= origin <= maximum:
                return False
            continue
        a, b = sorted(((minimum - origin) / step, (maximum - origin) / step))
        low, high = max(low, a), min(high, b)
        if low > high:
            return False
    return True


def demo():
    return {
        "fixture": "synthetic directed region graph and planar occluder",
        "coordinate_units": "metres; XY floor plane; no Z physics",
        "standard_complete_route": shortest_route(ZONES, PORTALS, "Entry", "Exit", "Cache", STANDARD),
        "wide_agent_route": shortest_route(ZONES, PORTALS, "Entry", "Exit", "Cache", WIDE),
        "without_item_route": shortest_route(ZONES, PORTALS, "Entry", "Exit", "Cache", STANDARD, can_collect_key=False),
        "reverse_return_route": shortest_route(ZONES, PORTALS, "Exit", "Entry", "Cache", STANDARD),
        "target_visibility": {
            "from_entry": not covers_segment((0, 0), (9, 0), (4, -1, 5, 1)),
            "from_side": not covers_segment((0, 3), (9, 0), (4, -1, 5, 1)),
        },
        "limitations": "No NavMesh, engine collision, physics, animation, character control or playtest telemetry.",
    }


def self_test(report):
    assert report["standard_complete_route"] == {
        "distance_m": 22.0, "route": ["Entry", "Hub", "Cache", "Hub", "Bridge", "Arena", "Exit"],
    }
    for name in ("wide_agent_route", "without_item_route", "reverse_return_route"):
        assert report[name]["route"] is None
    assert report["target_visibility"] == {"from_entry": False, "from_side": True}
    assert covers_segment((0, 1), (9, 1), (4, -1, 5, 1))
    assert not covers_segment((0, 1.1), (9, 1.1), (4, -1, 5, 1))
    broken = PORTALS + (Portal("Entry", "Missing", 2, 2, 2),)
    try:
        shortest_route(ZONES, broken, "Entry", "Exit", "Cache", STANDARD)
    except ValueError:
        pass
    else:
        raise AssertionError("missing zone accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = demo()
    if args.self_test:
        self_test(report)
    data = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(data, encoding="utf-8", newline="\n")
    print(data, end="")


if __name__ == "__main__":
    main()
