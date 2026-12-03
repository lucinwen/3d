"""Lesson 37 synthetic morph-target evaluator and compatibility checks."""

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import sys


FIXTURE = Path(__file__).with_name("blendshape-fixture.json")
TOL_CM = 1e-9
SINGLE_CHANNEL_PROBES = {
    "blink-left": "face.eye.blink.l",
    "blink-right": "face.eye.blink.r",
    "jaw-open": "face.jaw.open",
}
CHANNEL_IDS = set(SINGLE_CHANNEL_PROBES.values())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def vec3(row):
    require(isinstance(row, list) and len(row) == 3 and all(map(finite, row)),
            "expected a finite three-component vector")
    return [float(value) for value in row]


def digest(rows):
    data = json.dumps(rows, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def topology(rows, count):
    require(len(rows) > 0, "missing topology")
    for triangle in rows:
        require(len(triangle) == 3 and
                all(type(i) is int and 0 <= i < count for i in triangle) and
                len(set(triangle)) == 3, "invalid triangle index")
    return rows


def sparse(rows, count):
    result = {}
    for index, vector in rows:
        require(type(index) is int and 0 <= index < count, "sparse index outside base")
        require(index not in result, "duplicate sparse index")
        result[index] = vec3(vector)
    return result


def targets(mesh, key, count):
    result = {}
    for row in mesh["targets"]:
        name = row[key]
        require(isinstance(name, str) and bool(name), "empty or invalid target name")
        require(name not in result, "duplicate target name")
        require(row["base_revision"] == mesh["base_revision"], "target base revision mismatch")
        result[name] = sparse(row["position_deltas"], count)
    return result


def point_to_receiver_cm(point):
    x, y, z = point
    return [100 * x + 2, -100 * z + 3, 100 * y + 4]


def evaluate(base, deltas, weights, full_weight):
    output = [row.copy() for row in base]
    for name, control in weights.items():
        require(name in deltas, "unknown channel weight")
        require(finite(control) and 0 <= control <= full_weight,
                "weight outside declared range")
        weight = control / full_weight
        for index, delta in deltas[name].items():
            for axis, component in enumerate(delta):
                output[index][axis] += weight * component
    return output


def max_error_cm(expected, actual):
    return max(math.dist(left, right) for left, right in zip(expected, actual, strict=True))


def build_report(fixture):
    require(fixture["schema_version"] == "lesson37.blendshape/1",
            "unsupported fixture schema")
    source, receiver, binding = (fixture[key] for key in ("source", "receiver", "binding"))
    require(fixture["lod"] == "LOD0", "unsupported LOD")
    require(source["coordinate_profile"] == "face-local-rh-m" and
            receiver["coordinate_profile"] == "receiver-local-rh-cm",
            "unsupported coordinate profile")
    require(source["base_revision"] == receiver["base_revision"], "base revision mismatch")
    require(binding["receiver_profile_version"] == receiver["profile_version"],
            "receiver profile version mismatch")
    require(binding["map_version"] == "face-map/1", "unsupported name map")
    for weight in (binding["receiver_full_weight"], receiver["full_weight"]):
        require(finite(weight) and weight > 0, "invalid full-weight calibration")

    source_base = [vec3(row) for row in source["positions"]]
    receiver_base = [vec3(row) for row in receiver["positions"]]
    count = len(source_base)
    require(count > 0 and len(receiver_base) == count, "vertex count mismatch")
    source_indices = topology(source["triangles"], count)
    receiver_indices = topology(receiver["triangles"], count)
    neutral_hash = digest(source_base)
    index_hash = digest(source_indices)
    require(neutral_hash == binding["source_neutral_sha256"], "source neutral binding mismatch")
    require(index_hash == binding["source_index_sha256"], "source index binding mismatch")
    require(source_indices == receiver_indices, "receiver index binding mismatch")

    source_targets = targets(source, "id", count)
    receiver_targets = targets(receiver, "name", count)
    name_map = binding["target_names"]
    require(set(source_targets) == CHANNEL_IDS and set(name_map) == CHANNEL_IDS,
            "required semantic channels do not match")
    require(all(isinstance(name, str) for name in name_map.values()), "invalid receiver alias")
    require(len(set(name_map.values())) == len(name_map), "receiver alias collision")
    require(set(name_map.values()) <= receiver_targets.keys(), "required receiver channel missing")

    runtime_slots = {name: slot for slot, name in enumerate(receiver_targets)}
    poses = []
    seen_probes = set()
    for probe in fixture["probes"]:
        probe_id, weights = probe["id"], probe["weights"]
        require(probe_id not in seen_probes, "duplicate probe id")
        seen_probes.add(probe_id)
        if probe_id == "neutral":
            require(not weights, "neutral probe must use zero weights")
        if probe_id in SINGLE_CHANNEL_PROBES:
            require(weights == {SINGLE_CHANNEL_PROBES[probe_id]: 1},
                    "single-channel probe must use its full weight")
        if probe_id == "mixed":
            require(set(weights) == CHANNEL_IDS and all(finite(w) and w > 0 for w in weights.values())
                    and any(w < 1 for w in weights.values()), "mixed probe must include a partial weight")
        source_pose = evaluate(source_base, source_targets, weights, 1)
        expected = [point_to_receiver_cm(point) for point in source_pose]
        command = {
            name_map[channel]: weight * binding["receiver_full_weight"]
            for channel, weight in weights.items()
        }
        actual = evaluate(receiver_base, receiver_targets, command, receiver["full_weight"])
        gold = sparse(probe["expected_cm"], count)
        require(bool(gold), "missing golden probe")
        replay_error = max_error_cm(expected, actual)
        golden_error = max(math.dist(actual[index], point) for index, point in gold.items())
        require(replay_error <= TOL_CM and golden_error <= TOL_CM,
                f"pose mismatch: {probe_id} (replay={replay_error:.6g} cm, golden={golden_error:.6g} cm)")
        poses.append({
            "id": probe_id,
            "receiver_commands": command,
            "max_replay_error_cm": replay_error,
            "max_golden_error_cm": golden_error,
            "checked_golden_vertices": {
                str(index): [round(value, 12) for value in actual[index]] for index in gold
            },
        })
    require(seen_probes == {"neutral", "mixed", *SINGLE_CHANNEL_PROBES},
            "required probe IDs do not match")
    return {
        "status": "pass",
        "asset_id": fixture["asset_id"],
        "lod": fixture["lod"],
        "source_neutral_sha256": neutral_hash,
        "source_index_sha256": index_hash,
        "receiver_profile_version": receiver["profile_version"],
        "map_version": binding["map_version"],
        "vertex_count": count,
        "tolerance_cm": TOL_CM,
        "receiver_slot_for_semantic_id": {
            channel: runtime_slots[name] for channel, name in name_map.items()
        },
        "poses": poses,
        "scope": "synthetic position-only fixture, no production format or engine",
    }


def self_test(fixture):
    report = build_report(fixture)
    by_id = {pose["id"]: pose for pose in report["poses"]}
    expected = {
        "face.eye.blink.l": 2,
        "face.eye.blink.r": 1,
        "face.jaw.open": 0,
    }
    require(report["receiver_slot_for_semantic_id"] == expected, "receiver slot lookup")
    require(by_id["mixed"]["receiver_commands"] ==
            {"blink_L": 50.0, "blink_R": 100.0, "jaw_open": 75.0}, "weight calibration")
    checks = ["five reference poses", "receiver slot lookup", "mixed weight calibration"]

    def expect_failure(label, message, mutate):
        candidate = copy.deepcopy(fixture)
        mutate(candidate)
        try:
            build_report(candidate)
        except ValueError as error:
            require(str(error).startswith(message), f"{label}: unexpected diagnostic: {error}")
            checks.append(label)
        else:
            raise ValueError(f"{label}: accepted invalid case")

    def reorder_source_vertices(data):
        points = data["source"]["positions"]
        points[0], points[1] = points[1], points[0]

    def reverse_first_face(data):
        data["receiver"]["triangles"][0].reverse()

    def reuse_alias(data):
        data["binding"]["target_names"]["face.eye.blink.r"] = "blink_L"

    def swap_eye_names(data):
        names = data["binding"]["target_names"]
        names["face.eye.blink.l"], names["face.eye.blink.r"] = (
            names["face.eye.blink.r"], names["face.eye.blink.l"]
        )

    def add_translation_to_delta(data):
        data["receiver"]["targets"][2]["position_deltas"][0][1] = [2, 3.1, 3.2]

    expect_failure("empty single-channel probe rejected", "single-channel probe must use its full weight",
                   lambda data: data["probes"][1].update(weights={}))
    expect_failure("same-count vertex reorder rejected", "source neutral binding mismatch",
                   reorder_source_vertices)
    expect_failure("receiver index-buffer change rejected", "receiver index binding mismatch",
                   reverse_first_face)
    expect_failure("stale target base rejected", "target base revision mismatch",
                   lambda data: data["source"]["targets"][0].update(base_revision="neutral-v0"))
    expect_failure("stale receiver profile rejected", "receiver profile version mismatch",
                   lambda data: data["receiver"].update(profile_version="mock-receiver/2"))
    expect_failure("duplicate alias rejected", "receiver alias collision", reuse_alias)
    expect_failure("missing alias rejected", "required receiver channel missing",
                   lambda data: data["receiver"]["targets"].pop())
    expect_failure("left-right name swap exposed", "pose mismatch: blink-left", swap_eye_names)
    expect_failure("incorrect weight scale exposed", "pose mismatch: blink-left",
                   lambda data: data["binding"].update(receiver_full_weight=1))
    expect_failure("translation on delta exposed", "pose mismatch: blink-left",
                   add_translation_to_delta)
    return {"status": "pass", "checks_passed": len(checks), "checks": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=FIXTURE)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        fixture = json.loads(args.input.read_text(encoding="utf-8-sig"))
        result = self_test(fixture) if args.self_test else build_report(fixture)
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
        print(f"blendshape validation failed: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
