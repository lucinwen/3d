"""Deterministic points, hard constraints, and stable outputs for a synthetic map."""

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
from itertools import combinations
import json
from pathlib import Path


@dataclass(frozen=True)
class Profile:
    version: str
    seed: int
    quota: int
    minimum_clearance_cm: int
    reserved_y_cm: tuple[int, int]


DEFAULT = Profile("courtyard-v1", 2026, 8, 350, (400, 600))
POINTS = tuple((x, y) for y in range(0, 1101, 100) for x in range(0, 1001, 100))


def json_hash(value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def spacing_squared(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def generate(profile, candidates=POINTS):
    if (type(profile.seed) is not int or profile.quota < 0 or profile.minimum_clearance_cm <= 0
            or profile.reserved_y_cm[0] > profile.reserved_y_cm[1]):
        raise ValueError("invalid generation profile")
    points = {tuple(point) for point in candidates}
    if any(len(point) != 2 or any(type(value) is not int for value in point) for point in points):
        raise ValueError("expected pairs of integer centimetres")
    ordered = sorted(points, key=lambda point: (json_hash([profile.version, profile.seed, point]), point))
    selected = []
    rejects = Counter()
    threshold = profile.minimum_clearance_cm ** 2
    start, end = profile.reserved_y_cm
    for point in ordered:
        if len(selected) == profile.quota:
            break
        if start <= point[1] <= end:
            rejects["corridor_reserved"] += 1
        elif any(spacing_squared(previous, point) < threshold for previous in selected):
            rejects["minimum_clearance"] += 1
        else:
            selected.append(point)
    placements = [
        {"id": json_hash([profile.version, "props", point])[:16], "xy_cm": list(point),
         "variant": int(json_hash([profile.seed, "variant", point])[:8], 16) % 3}
        for point in selected
    ]
    return {"status": "complete" if len(placements) == profile.quota else "incomplete",
            "profile": profile.version, "seed": profile.seed, "requested": profile.quota,
            "candidate_count": len(points), "placed": len(placements),
            "placements": placements, "reject_counts_before_stop": dict(sorted(rejects.items())),
            "placement_digest": json_hash(placements)}


def demo():
    first = generate(DEFAULT)
    alternative = Profile(DEFAULT.version, 23, DEFAULT.quota, DEFAULT.minimum_clearance_cm, DEFAULT.reserved_y_cm)
    infeasible = Profile(DEFAULT.version, 2026, 8, 5000, DEFAULT.reserved_y_cm)
    return {"fixture": "grid-defined courtyard; synthetic, no game engine", "default": first,
            "alternative_seed": generate(alternative), "overconstrained": generate(infeasible)}


def self_test(report):
    assert report["default"]["placed"] == 8
    assert generate(DEFAULT, reversed(POINTS)) == report["default"]
    assert generate(DEFAULT, list(POINTS) + [POINTS[0]]) == report["default"]
    assert report["alternative_seed"]["placement_digest"] != report["default"]["placement_digest"]
    assert report["overconstrained"]["status"] == "incomplete"
    assert report["overconstrained"]["placed"] == 1
    points = [entry["xy_cm"] for entry in report["default"]["placements"]]
    assert not any(DEFAULT.reserved_y_cm[0] <= point[1] <= DEFAULT.reserved_y_cm[1] for point in points)
    assert all(spacing_squared(a, b) >= DEFAULT.minimum_clearance_cm ** 2 for a, b in combinations(points, 2))
    assert generate(Profile("x", 1, 0, 100, (20, 30)))["placed"] == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = demo()
    if args.self_test:
        self_test(report)
    text = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")


if __name__ == "__main__":
    main()
