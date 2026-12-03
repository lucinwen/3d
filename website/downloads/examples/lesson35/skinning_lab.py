"""Evaluate linear blend skinning on a fixed synthetic elbow and sleeve fixture."""

import argparse
import json
import math
from pathlib import Path


WEIGHT_TOLERANCE = 1e-12
INFLUENCE_CAP = 2  # A fixture requirement, not a format or engine limit.
JOINTS = frozenset({"upper", "forearm", "other_hand"})
VERTICES = {
    "upper_anchor": (0.0, 0.0, 0.0),
    "elbow_center": (1.0, 0.0, 0.0),
    "elbow_ring": (1.0, 1.0, 0.0),
    "forearm_tip": (2.0, 0.0, 0.0),
    "sleeve": (0.0, 1.0, 0.0),
}
RAW_WEIGHTS = {
    "upper_anchor": {"upper": 1.0},
    "elbow_center": {"upper": 0.5, "forearm": 0.5},
    "elbow_ring": {"upper": 0.6, "forearm": 0.6, "other_hand": 0.1},
    "forearm_tip": {"forearm": 1.0},
    "sleeve": {"upper": 0.8, "other_hand": 0.2},
}
ALLOWED_JOINTS = {
    "upper_anchor": {"upper"},
    "elbow_center": {"upper", "forearm"},
    "elbow_ring": {"upper", "forearm"},
    "forearm_tip": {"forearm"},
    "sleeve": {"upper"},
}


def multiply(left, right):
    """Multiply row-stored 4×4 matrices acting on column vectors."""
    return tuple(
        tuple(math.fsum(left[row][k] * right[k][col] for k in range(4)) for col in range(4))
        for row in range(4)
    )


def translate(x, y, z):
    return ((1, 0, 0, x), (0, 1, 0, y), (0, 0, 1, z), (0, 0, 0, 1))


def rotation_x(degrees):
    cosine = math.cos(math.radians(degrees))
    sine = math.sin(math.radians(degrees))
    return ((1, 0, 0, 0), (0, cosine, -sine, 0), (0, sine, cosine, 0), (0, 0, 0, 1))


def rotation_z(degrees):
    cosine = math.cos(math.radians(degrees))
    sine = math.sin(math.radians(degrees))
    return ((cosine, -sine, 0, 0), (sine, cosine, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))


MESH_TO_WORLD = translate(10, 2, 0)
WORLD_TO_MESH = translate(-10, -2, 0)
BIND_WORLD = {
    "upper": MESH_TO_WORLD,
    "forearm": multiply(MESH_TO_WORLD, translate(1, 0, 0)),
    "other_hand": multiply(MESH_TO_WORLD, translate(-2, 0, 0)),
}
INVERSE_BIND_WORLD = {
    "upper": WORLD_TO_MESH,
    "forearm": translate(-11, -2, 0),
    "other_hand": translate(-8, -2, 0),
}


def skin_matrices(pose_world, world_to_output=WORLD_TO_MESH):
    """Compose output-from-world × joint pose × inverse bind × mesh-to-world."""
    return {
        joint: multiply(
            multiply(world_to_output, pose),
            multiply(INVERSE_BIND_WORLD[joint], MESH_TO_WORLD),
        )
        for joint, pose in pose_world.items()
    }


def normalize_weights(raw, allowed=JOINTS, cap=len(JOINTS)):
    """Validate values, apply a trusted mask, keep top-k and normalize."""
    if cap < 1:
        raise ValueError("influence cap must be positive")
    for joint, weight in raw.items():
        if joint not in JOINTS:
            raise ValueError(f"unknown joint: {joint}")
        if not math.isfinite(weight) or weight < 0:
            raise ValueError(f"invalid weight for joint: {joint}")
    candidates = [(joint, weight) for joint, weight in raw.items() if weight > 0 and joint in allowed]
    kept = sorted(candidates, key=lambda pair: (-pair[1], pair[0]))[:cap]
    total = math.fsum(weight for _, weight in kept)
    if total <= WEIGHT_TOLERANCE:
        raise ValueError("no positive weight mass after filtering")
    return {joint: weight / total for joint, weight in kept}


def skin_vertex(vertex, weights, palette):
    """Evaluate LBS for one position with an already validated sparse weight row."""
    point = (*vertex, 1.0)
    return tuple(
        math.fsum(
            weight * math.fsum(a * b for a, b in zip(palette[joint][axis], point))
            for joint, weight in weights.items()
        )
        for axis in range(3)
    )


def deform(weights, pose_world):
    palette = skin_matrices(pose_world)
    return {vertex_id: skin_vertex(point, weights[vertex_id], palette)
            for vertex_id, point in VERTICES.items()}


def max_rest_displacement(points):
    return max(math.dist(points[vertex_id], point) for vertex_id, point in VERTICES.items())


def round_points(points):
    return {vertex_id: [round(value, 9) + 0.0 for value in point]
            for vertex_id, point in points.items()}


def build_report():
    baseline = {vertex_id: normalize_weights(raw) for vertex_id, raw in RAW_WEIGHTS.items()}
    repaired = {
        vertex_id: normalize_weights(raw, ALLOWED_JOINTS[vertex_id], INFLUENCE_CAP)
        for vertex_id, raw in RAW_WEIGHTS.items()
    }
    bend = {**BIND_WORLD, "forearm": multiply(BIND_WORLD["forearm"], rotation_z(90))}
    twist = {**BIND_WORLD, "forearm": multiply(BIND_WORLD["forearm"], rotation_x(120))}
    move_other_hand = {
        **BIND_WORLD,
        "other_hand": multiply(translate(0, 0, 1), BIND_WORLD["other_hand"]),
    }
    baseline_rest = deform(baseline, BIND_WORLD)
    repaired_rest = deform(repaired, BIND_WORLD)
    baseline_probe = deform(baseline, move_other_hand)
    repaired_probe = deform(repaired, move_other_hand)
    twisted = deform(repaired, twist)
    radius = math.dist(twisted["elbow_ring"], twisted["elbow_center"])
    bind_radius = math.dist(VERTICES["elbow_ring"], VERTICES["elbow_center"])
    return {
        "schema_version": "skinning-lab/1",
        "data_provenance": "synthetic fixture",
        "position_unit": "m",
        "output_space": "fixed mesh local",
        "vertex_count": len(VERTICES),
        "influence_cap": INFLUENCE_CAP,
        "raw_audit": {
            "bad_weight_sum": [vertex_id for vertex_id, raw in RAW_WEIGHTS.items()
                               if abs(math.fsum(raw.values()) - 1.0) > WEIGHT_TOLERANCE],
            "over_cap": [vertex_id for vertex_id, raw in RAW_WEIGHTS.items()
                         if sum(weight > 0 for weight in raw.values()) > INFLUENCE_CAP],
            "outside_allowed_joints": {
                vertex_id: invalid
                for vertex_id, raw in RAW_WEIGHTS.items()
                if (invalid := sorted(joint for joint, weight in raw.items()
                                      if weight > 0 and joint not in ALLOWED_JOINTS[vertex_id]))
            },
        },
        "repaired_weights": repaired,
        "rest_max_displacement_m": {
            "normalize_only": round(max_rest_displacement(baseline_rest), 9),
            "repaired": round(max_rest_displacement(repaired_rest), 9),
        },
        "other_hand_probe": {
            "excursion_world_m": [0.0, 0.0, 1.0],
            "sleeve_displacement_m": {
                "normalize_only": round(math.dist(baseline_probe["sleeve"], VERTICES["sleeve"]), 9),
                "repaired": round(math.dist(repaired_probe["sleeve"], VERTICES["sleeve"]), 9),
            },
        },
        "repaired_bend_z_90_deg_m": round_points(deform(repaired, bend)),
        "repaired_twist_x_120_deg": {
            "bind_radius_m": bind_radius,
            "pose_radius_m": round(radius, 9),
            "radius_ratio": round(radius / bind_radius, 9),
        },
    }


def require_close(actual, expected):
    if abs(actual - expected) > 1e-10 or not math.isfinite(actual):
        raise AssertionError(f"expected {expected}, got {actual}")


def require_equal(actual, expected):
    if actual != expected:
        raise AssertionError(f"expected {expected}, got {actual}")


def require_rejected(raw, message, allowed=JOINTS):
    try:
        normalize_weights(raw, allowed)
    except ValueError as error:
        if message in str(error):
            return
        raise AssertionError(f"unexpected failure: {error}") from error
    raise AssertionError(f"expected rejection: {message}")


def self_test(report):
    raw_audit = report["raw_audit"]
    require_equal(raw_audit["bad_weight_sum"], ["elbow_ring"])
    require_equal(raw_audit["over_cap"], ["elbow_ring"])
    require_equal(raw_audit["outside_allowed_joints"], {
        "elbow_ring": ["other_hand"], "sleeve": ["other_hand"],
    })
    require_equal(normalize_weights({"upper": 0.2, "forearm": 0.2}, cap=1), {"forearm": 1.0})
    for vertex_id, weights in report["repaired_weights"].items():
        require_close(math.fsum(weights.values()), 1.0)
        if not (0 < len(weights) <= INFLUENCE_CAP and weights.keys() <= ALLOWED_JOINTS[vertex_id]):
            raise AssertionError(f"invalid repaired influences for {vertex_id}: {weights}")
    require_rejected({"upper": 0.0}, "no positive weight mass")
    require_rejected({"other_hand": 0.5}, "no positive weight mass", {"upper"})
    require_rejected({"upper": -0.2}, "invalid weight")
    require_rejected({"upper": math.nan}, "invalid weight")
    require_rejected({"upper": math.inf}, "invalid weight")
    require_rejected({"unmapped_joint": 1.0}, "unknown joint")

    # A common translation should be seen exactly once even with nonidentity mesh placement.
    shifted_world = {joint: multiply(translate(0, 0, 4), matrix)
                     for joint, matrix in BIND_WORLD.items()}
    shifted = deform(report["repaired_weights"], shifted_world)
    for vertex_id, (x, y, z) in VERTICES.items():
        require_close(math.dist(shifted[vertex_id], (x, y, z + 4)), 0)
    for displacement in report["rest_max_displacement_m"].values():
        require_close(displacement, 0)
    bend = report["repaired_bend_z_90_deg_m"]
    require_close(math.dist(bend["forearm_tip"], (1, 1, 0)), 0)
    require_close(math.dist(bend["elbow_ring"], (0.5, 0.5, 0)), 0)
    probe = report["other_hand_probe"]["sleeve_displacement_m"]
    require_close(probe["normalize_only"], 0.2)
    require_close(probe["repaired"], 0)
    require_close(report["repaired_twist_x_120_deg"]["radius_ratio"], 0.5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true", help="check analytical fixture results")
    parser.add_argument("--output", type=Path, help="write the JSON report to this file")
    args = parser.parse_args()
    report = build_report()
    if args.self_test:
        self_test(report)
    encoded = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.output:
        args.output.write_bytes(encoded.encode("utf-8"))
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
