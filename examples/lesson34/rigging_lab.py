"""Validate a teaching skeleton and evaluate its rigid transforms."""
import argparse
from collections import deque
import hashlib
import json
import math
from pathlib import Path
import re


PROFILE = "left-arm-rigid/1"
COORDINATES = {"handedness": "right", "up": "+Y", "forward": "+Z", "length_unit": "m"}
REQUIRED_PARENTS = {"root": None, "upper_arm_l": "root", "forearm_l": "upper_arm_l", "hand_l": "forearm_l"}
QUATERNION_TOLERANCE = 1e-6


def vector(values, size, label):
    if not isinstance(values, list) or len(values) != size:
        raise ValueError(f"{label} must contain {size} numbers")
    if any(type(value) not in (int, float) for value in values):
        raise ValueError(f"{label} must contain JSON numbers")
    try:
        result = tuple(map(float, values))
    except OverflowError as error:
        raise ValueError(f"{label} must be finite") from error
    if not all(map(math.isfinite, result)):
        raise ValueError(f"{label} must be finite")
    return result


def local_transform(record, label):
    if not isinstance(record, dict) or set(record) != {"translation_m", "rotation_xyzw"}:
        raise ValueError(f"{label} needs translation_m and rotation_xyzw; scale and shear are unsupported")
    translation = vector(record["translation_m"], 3, f"{label}.translation_m")
    quaternion = vector(record["rotation_xyzw"], 4, f"{label}.rotation_xyzw")
    length = math.hypot(*quaternion)
    if abs(length - 1) > QUATERNION_TOLERANCE:
        raise ValueError(f"{label} quaternion must be unit length")
    x, y, z, w = (value / length for value in quaternion)
    rotation = (
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
    )
    return rotation, translation


def rotate(rotation, vector):
    return tuple(sum(a * b for a, b in zip(row, vector)) for row in rotation)


def compose_pair(parent, child):
    parent_rotation, parent_translation = parent
    child_rotation, child_translation = child
    rotation = tuple(zip(*(rotate(parent_rotation, column) for column in zip(*child_rotation))))
    translation = tuple(a + b for a, b in zip(rotate(parent_rotation, child_translation), parent_translation))
    if not all(map(math.isfinite, translation)):
        raise ValueError("composed translation must be finite")
    return rotation, translation


def rigid_inverse(transform):
    rotation, translation = transform
    transpose = tuple(zip(*rotation))
    return transpose, rotate(transpose, tuple(-value for value in translation))


def parent_order(joints):
    children = {joint_id: [] for joint_id in joints}
    roots = []
    for joint_id, joint in joints.items():
        parent = joint["parent_id"]
        if parent is None:
            roots.append(joint_id)
        elif parent not in joints:
            raise ValueError(f"{joint_id} references unknown parent {parent}")
        else:
            children[parent].append(joint_id)
    queue = deque(roots)
    order = []
    while queue:
        joint_id = queue.popleft()
        order.append(joint_id)
        queue.extend(children[joint_id])
    if len(order) != len(joints):
        raise ValueError("cycle in joint hierarchy")
    if len(roots) != 1:
        raise ValueError(f"profile requires exactly one root, found {len(roots)}")
    return order


def validate(document):
    if not isinstance(document, dict):
        raise ValueError("input must be an object")
    if document.get("schema_version") != "academy-rig/1" or document.get("profile") != PROFILE:
        raise ValueError("unsupported schema_version or profile")
    if document.get("coordinates") != COORDINATES:
        raise ValueError("coordinate convention must match the teaching profile")
    if not isinstance(document.get("asset_id"), str) or not document["asset_id"].strip():
        raise ValueError("asset_id must be a nonempty string")
    if not isinstance(document.get("joints"), list) or not document["joints"]:
        raise ValueError("joints must be a nonempty array")

    joints = {}
    name_to_id = {}
    for index, joint in enumerate(document["joints"]):
        if not isinstance(joint, dict) or set(joint) != {
            "joint_id", "name", "parent_id", "role", "rest_local", "bind_local"
        }:
            raise ValueError(f"joints[{index}] has invalid fields")
        joint_id, name, parent = joint["joint_id"], joint["name"], joint["parent_id"]
        if not isinstance(joint_id, str) or not joint_id.strip() or joint_id in joints:
            raise ValueError(f"joints[{index}] has empty, invalid or duplicate joint_id")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", name) or name in name_to_id:
            raise ValueError(f"{joint_id} has invalid or duplicate name")
        if parent is not None and not isinstance(parent, str):
            raise ValueError(f"{joint_id}.parent_id must be a joint ID or null")
        if joint["role"] not in ("deform", "helper"):
            raise ValueError(f"{joint_id}.role must be deform or helper")
        joints[joint_id] = joint
        name_to_id[name] = joint_id

    order = parent_order(joints)
    for name, expected_parent in REQUIRED_PARENTS.items():
        if name not in name_to_id:
            raise ValueError(f"missing required joint {name}")
        parent = joints[name_to_id[name]]["parent_id"]
        actual_parent = None if parent is None else joints[parent]["name"]
        if actual_parent != expected_parent:
            raise ValueError(f"{name} requires parent {expected_parent}, found {actual_parent}")
    return joints, order


def compose(joints, order, locals_by_id):
    transforms = {}
    for joint_id in order:
        parent = joints[joint_id]["parent_id"]
        local = locals_by_id[joint_id]
        transforms[joint_id] = local if parent is None else compose_pair(transforms[parent], local)
    return transforms


def evaluate(document):
    joints, order = validate(document)
    rest_local = {joint_id: local_transform(joint["rest_local"], f"{joint_id}.rest_local")
                  for joint_id, joint in joints.items()}
    bind_local = {joint_id: local_transform(joint["bind_local"], f"{joint_id}.bind_local")
                  for joint_id, joint in joints.items()}
    pose_local = rest_local.copy()
    overrides = document.get("pose_local_overrides", {})
    if not isinstance(overrides, dict):
        raise ValueError("pose_local_overrides must be an object")
    for joint_id, record in overrides.items():
        if joint_id not in joints:
            raise ValueError(f"unknown pose joint {joint_id}")
        pose_local[joint_id] = local_transform(record, f"{joint_id}.pose_override")

    rest = compose(joints, order, rest_local)
    bind = compose(joints, order, bind_local)
    pose = compose(joints, order, pose_local)
    bind_products = [compose_pair(transform, rigid_inverse(transform)) for transform in bind.values()]
    basis_residual = max(abs(rotation[i][j] - int(i == j))
                         for rotation, _ in bind_products for i in range(3) for j in range(3))
    return {
        "schema_version": "academy-rig-report/1",
        "asset_id": document["asset_id"],
        "profile": PROFILE,
        "joint_count": len(order),
        "joint_order": order,
        "joint_origins_m": {
            joint_id: {label: [round(value, 10) + 0.0 for value in transforms[joint_id][1]]
                       for label, transforms in (("rest", rest), ("bind", bind), ("pose", pose))}
            for joint_id in order
        },
        "bind_identity_max_position_error_m": max(math.hypot(*translation) for _, translation in bind_products),
        "bind_identity_max_basis_component_error": basis_residual,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path(__file__).with_name("rig-fixture.json"))
    args = parser.parse_args()
    try:
        data = args.input.read_bytes()
        report = evaluate(json.loads(data))
    except (OSError, ValueError) as error:
        parser.exit(2, f"rig validation failed: {error}\n")
    report["input_sha256"] = hashlib.sha256(data).hexdigest()
    print(json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
