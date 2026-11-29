"""Lesson 36: deterministic synthetic animation and retargeting checks."""
import argparse
from bisect import bisect_right
from dataclasses import dataclass
import json
import math
from pathlib import Path


Vec3 = tuple[float, float, float]
Quat = tuple[float, float, float, float]
EPSILON = 1e-9
IDENTITY: Quat = (0.0, 0.0, 0.0, 1.0)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def normalized(q: Quat) -> Quat:
    magnitude = math.sqrt(dot(q, q))
    if not math.isfinite(magnitude) or magnitude <= EPSILON:
        raise ValueError("expected a finite, nonzero quaternion")
    return tuple(value / magnitude for value in q)


def slerp(q0: Quat, q1: Quat, u: float) -> Quat:
    q0, q1 = normalized(q0), normalized(q1)
    if dot(q0, q1) < 0.0:
        q1 = tuple(-value for value in q1)
    cosine = min(1.0, dot(q0, q1))
    if cosine > 0.9995:
        return normalized(tuple((1 - u) * a + u * b for a, b in zip(q0, q1)))
    angle = math.acos(cosine)
    k0 = math.sin((1 - u) * angle) / math.sin(angle)
    k1 = math.sin(u * angle) / math.sin(angle)
    return normalized(tuple(k0 * a + k1 * b for a, b in zip(q0, q1)))


def quaternion_product(q: Quat, r: Quat) -> Quat:
    x, y, z, w = q
    a, b, c, d = r
    return (
        w * a + x * d + y * c - z * b,
        w * b - x * c + y * d + z * a,
        w * c + x * b - y * a + z * d,
        w * d - x * a - y * b - z * c,
    )


def conjugate(q: Quat) -> Quat:
    x, y, z, w = q
    return -x, -y, -z, w


def rotate(q: Quat, v: Vec3) -> Vec3:
    return quaternion_product(quaternion_product(q, (*v, 0.0)), conjugate(q))[:3]


def axis_angle(axis: Vec3, degrees: float) -> Quat:
    half_angle = math.radians(degrees) / 2
    return normalized((*[x * math.sin(half_angle) for x in axis], math.cos(half_angle)))


def angle_error_deg(a: Quat, b: Quat) -> float:
    relative = quaternion_product(conjugate(normalized(a)), normalized(b))
    return math.degrees(2 * math.atan2(math.hypot(*relative[:3]), abs(relative[3])))


@dataclass(frozen=True)
class Track:
    times_s: tuple[float, ...]
    values: tuple[tuple[float, ...], ...]
    mode: str

    def __post_init__(self):
        if not self.times_s or len(self.times_s) != len(self.values):
            raise ValueError("every track requires one value per key time")
        if any(not math.isfinite(t) for t in self.times_s):
            raise ValueError("key times must be finite")
        if any(b <= a for a, b in zip(self.times_s, self.times_s[1:])):
            raise ValueError("key times must be strictly increasing")
        if self.mode not in {"STEP", "LINEAR", "SLERP"}:
            raise ValueError("unsupported track interpolation")
        width = len(self.values[0])
        if width == 0 or any(len(value) != width for value in self.values):
            raise ValueError("key values must have consistent nonzero width")
        if any(not math.isfinite(x) for value in self.values for x in value):
            raise ValueError("key values must be finite")
        if self.mode == "SLERP":
            if width != 4:
                raise ValueError("rotation keys require xyzw quaternions")
            object.__setattr__(self, "values", tuple(normalized(q) for q in self.values))

    def sample(self, t_s: float) -> tuple[float, ...]:
        if not math.isfinite(t_s):
            raise ValueError("sample time must be finite")
        right = bisect_right(self.times_s, t_s)
        if right == 0:
            return self.values[0]
        if right == len(self.times_s) or self.mode == "STEP":
            return self.values[right - 1]
        left = right - 1
        u = (t_s - self.times_s[left]) / (self.times_s[right] - self.times_s[left])
        a, b = self.values[left], self.values[right]
        if self.mode == "SLERP":
            return slerp(a, b, u)
        return tuple((1 - u) * x + u * y for x, y in zip(a, b))


@dataclass(frozen=True)
class Rigid:
    translation_m: Vec3 = (0.0, 0.0, 0.0)
    rotation: Quat = IDENTITY

    def compose(self, right: "Rigid") -> "Rigid":
        moved = rotate(self.rotation, right.translation_m)
        return Rigid(
            tuple(a + b for a, b in zip(self.translation_m, moved)),
            normalized(quaternion_product(self.rotation, right.rotation)),
        )

    def inverse(self) -> "Rigid":
        q_inverse = conjugate(self.rotation)
        return Rigid(
            rotate(q_inverse, tuple(-v for v in self.translation_m)),
            q_inverse,
        )


@dataclass(frozen=True)
class RootClip:
    duration_s: float
    translation: Track
    rotation: Track

    def pose(self, t_s: float) -> Rigid:
        return Rigid(self.translation.sample(t_s), self.rotation.sample(t_s))

    def unwrapped(self, t_s: float) -> Rigid:
        """Root transform in the first frame's basis on a forward-only timeline."""
        if not math.isfinite(t_s) or t_s < 0.0:
            raise ValueError("unwrapped sample time must be finite and nonnegative")
        cycles, phase_s = divmod(t_s, self.duration_s)
        initial_inverse = self.pose(0.0).inverse()
        cycle = initial_inverse.compose(self.pose(self.duration_s))
        accumulated = Rigid()
        for _ in range(int(cycles)):
            accumulated = accumulated.compose(cycle)
        return accumulated.compose(initial_inverse.compose(self.pose(phase_s)))

    def delta(self, t0_s: float, t1_s: float) -> Rigid:
        return self.unwrapped(t0_s).inverse().compose(self.unwrapped(t1_s))


def leg_fk_m(hip_xz_m, lengths_m, angles_rad):
    hip_x_m, hip_z_m = hip_xz_m
    thigh_m, shin_m = lengths_m
    hip_rad, knee_rad = angles_rad
    shin_rad = hip_rad + knee_rad
    return (
        hip_x_m + thigh_m * math.cos(hip_rad) + shin_m * math.cos(shin_rad),
        hip_z_m + thigh_m * math.sin(hip_rad) + shin_m * math.sin(shin_rad),
    )


def leg_ik_rad(hip_xz_m, goal_xz_m, lengths_m):
    """One fixed bend branch of analytic two-link IK in the XZ plane."""
    dx_m, dz_m = (goal - start for start, goal in zip(hip_xz_m, goal_xz_m))
    thigh_m, shin_m = lengths_m
    cosine = (dx_m**2 + dz_m**2 - thigh_m**2 - shin_m**2) / (2 * thigh_m * shin_m)
    if abs(cosine) > 1 + EPSILON:
        return None
    knee_rad = math.acos(max(-1.0, min(1.0, cosine)))
    hip_rad = math.atan2(dz_m, dx_m) - math.atan2(
        shin_m * math.sin(knee_rad), thigh_m + shin_m * cosine
    )
    return hip_rad, knee_rad


def contact_metrics(points_xz_m, goal_xz_m, dt_s):
    if not points_xz_m:
        return {"stance_samples": 0, "stance_intervals": 0, "rms_slide_mps": None,
                "max_goal_error_m": None}
    speeds_mps = [abs(b[0] - a[0]) / dt_s for a, b in zip(points_xz_m, points_xz_m[1:])]
    return {
        "stance_samples": len(points_xz_m),
        "stance_intervals": len(speeds_mps),
        "rms_slide_mps": round(math.sqrt(sum(v**2 for v in speeds_mps) / len(speeds_mps)), 9)
        if speeds_mps else None,
        "max_goal_error_m": round(max(math.dist(p, goal_xz_m) for p in points_xz_m), 9),
    }


def build_report():
    duration_s = 1.0
    times_s = (0.0, 0.5, duration_s)
    rate_hz = 8
    sample_times_s = [index / rate_hz for index in range(rate_hz + 1)]
    up = (0.0, 0.0, 1.0)
    forward = (1.0, 0.0, 0.0)
    left = (0.0, 1.0, 0.0)
    turn = Track(times_s, tuple(axis_angle(up, angle) for angle in (0, 90, 180)), "SLERP")
    approved = RootClip(duration_s, Track(
        times_s, ((1.0, 2.0, 0.0), (2.0, 2.0, 0.0), (2.0, 3.0, 0.0)), "LINEAR"
    ), turn)
    candidate = RootClip(duration_s, Track(
        times_s, ((1.0, 2.0, 0.0), (2.0, 2.1, 0.0), (2.0, 3.0, 0.0)), "LINEAR"
    ), turn)
    direct_wrap = approved.delta(0.75, 1.25)
    split_wrap = approved.delta(0.75, 1.0).compose(approved.delta(1.0, 1.25))
    stationary = approved.unwrapped(2.0)
    basis = axis_angle(up, 90)
    source_delta = axis_angle(forward, 40)
    mapped_delta = quaternion_product(quaternion_product(basis, source_delta), conjugate(basis))
    antipodal = tuple(-x for x in turn.values[1])
    signal = Track((0.0, 0.5), ((0.0,), (1.0,)), "STEP")
    cycle_start = axis_angle(left, 5)
    cycle_end = axis_angle(left, 17)

    walk_x = Track((0.0, 1.0), ((0.0,), (0.8,)), "LINEAR")
    anchor_xz_m = (0.2, 0.0)
    source_lengths_m = (0.5, 0.5)
    target_lengths_m = (0.35, 0.35)
    points = {"source": [], "local_angle_copy": [], "stance_ik": []}
    for t_s in sample_times_s:
        if t_s > 0.5:
            break
        root_x_m = walk_x.sample(t_s)[0]
        source_hip = (root_x_m, 0.75)
        target_hip = (root_x_m, 0.525)
        source_angles = leg_ik_rad(source_hip, anchor_xz_m, source_lengths_m)
        target_angles = leg_ik_rad(target_hip, anchor_xz_m, target_lengths_m)
        if source_angles is None or target_angles is None:
            raise ValueError("the fixture stance goal must be reachable")
        points["source"].append(leg_fk_m(source_hip, source_lengths_m, source_angles))
        points["local_angle_copy"].append(leg_fk_m(target_hip, target_lengths_m, source_angles))
        points["stance_ik"].append(leg_fk_m(target_hip, target_lengths_m, target_angles))

    return {
        "schema_version": "animation-lab/1",
        "data_scope": "deterministic_synthetic_fixtures",
        "convention": {
            "basis": "right-handed; +X forward, +Y left, +Z up",
            "quaternion_order": "xyzw",
            "root_delta_frame": "root frame at the previous sample",
            "contact_frame": "fixed level world, XZ sagittal plane",
            "time_unit": "s",
            "length_unit": "m",
            "sample_rate_hz": rate_hz,
            "duration_s": duration_s,
            "endpoint_sample_included_for_regression": True,
            "sample_times_s": sample_times_s,
        },
        "interpolation": {
            "step_at_0_25_s": signal.sample(0.25)[0],
            "step_at_key_0_5_s": signal.sample(0.5)[0],
            "clamped_before_first_key": signal.sample(-0.25)[0],
            "slerp_yaw_angle_at_0_25_s_deg": round(angle_error_deg(IDENTITY, turn.sample(0.25)), 9),
            "antipodal_midpoint_error_deg": round(
                angle_error_deg(turn.values[1], slerp(turn.values[1], antipodal, 0.5)), 9
            ),
        },
        "root_motion": {
            "first_cycle_end_position_m": list(approved.unwrapped(1.0).translation_m),
            "second_segment_local_translation_m": [
                round(x, 9) for x in approved.delta(0.5, 1.0).translation_m
            ],
            "after_two_cycles_position_m": [round(x, 9) for x in stationary.translation_m],
            "after_two_cycles_rotation_error_to_start_deg": round(
                angle_error_deg(IDENTITY, stationary.rotation), 9
            ),
            "wrapped_step_translation_error_m": round(
                math.dist(direct_wrap.translation_m, split_wrap.translation_m), 9
            ),
            "wrapped_step_rotation_error_deg": round(
                angle_error_deg(direct_wrap.rotation, split_wrap.rotation), 9
            ),
        },
        "regression": {
            "reference": "synthetic approved turning clip, sampled on the same timeline",
            "path_max_position_error_m": round(max(
                math.dist(approved.unwrapped(t).translation_m, candidate.unwrapped(t).translation_m)
                for t in sample_times_s
            ), 9),
            "path_end_position_error_m": round(math.dist(
                approved.unwrapped(duration_s).translation_m,
                candidate.unwrapped(duration_s).translation_m
            ), 9),
            "reference_root_removed_joint_seam_deg": round(angle_error_deg(cycle_start, cycle_start), 9),
            "candidate_root_removed_joint_seam_deg": round(angle_error_deg(cycle_start, cycle_end), 9),
        },
        "retargeting": {
            "contact_window_s": [0.0, 0.5],
            "ground_anchor_xz_m": list(anchor_xz_m),
            "source_lengths_m": list(source_lengths_m),
            "target_lengths_m": list(target_lengths_m),
            "basis_conversion_error_deg": round(angle_error_deg(mapped_delta, axis_angle(left, 40)), 9),
            "contact": {
                name: contact_metrics(positions, anchor_xz_m, 1.0 / rate_hz)
                for name, positions in points.items()
            },
            "unreachable_goal_detected": leg_ik_rad((0.0, 0.525), (0.85, 0.0), target_lengths_m) is None,
        },
    }


def verify(report):
    interpolation = report["interpolation"]
    root = report["root_motion"]
    regression = report["regression"]
    retargeting = report["retargeting"]
    try:
        Track((0.0, 0.0), ((0.0,), (1.0,)), "LINEAR")
    except ValueError:
        duplicate_time_rejected = True
    else:
        duplicate_time_rejected = False
    checks = {
        "duplicate_key_times_rejected": duplicate_time_rejected,
        "step_boundary_and_clamp": interpolation["step_at_0_25_s"] == 0
        and interpolation["step_at_key_0_5_s"] == 1
        and interpolation["clamped_before_first_key"] == 0,
        "slerp_uses_shortest_orientation_path": interpolation["slerp_yaw_angle_at_0_25_s_deg"] == 45
        and interpolation["antipodal_midpoint_error_deg"] == 0,
        "root_delta_uses_previous_root_basis": root["second_segment_local_translation_m"] == [1, 0, 0],
        "turning_cycle_composes_rigid_transforms": root["after_two_cycles_position_m"] == [0, 0, 0]
        and root["after_two_cycles_rotation_error_to_start_deg"] == 0,
        "cross_cycle_delta_matches_split": root["wrapped_step_translation_error_m"] == 0
        and root["wrapped_step_rotation_error_deg"] == 0,
        "endpoint_equal_but_path_and_pose_regress": regression["path_end_position_error_m"] == 0
        and regression["path_max_position_error_m"] == 0.1
        and regression["reference_root_removed_joint_seam_deg"] == 0
        and regression["candidate_root_removed_joint_seam_deg"] == 12,
        "rotation_change_of_basis": retargeting["basis_conversion_error_deg"] == 0,
        "fk_exposes_slide_and_ik_restores_stance": retargeting["contact"]["source"]["rms_slide_mps"] == 0
        and retargeting["contact"]["local_angle_copy"]["rms_slide_mps"] == 0.24
        and retargeting["contact"]["stance_ik"]["rms_slide_mps"] == 0
        and retargeting["contact"]["stance_ik"]["max_goal_error_m"] == 0,
        "unreachable_goal_detected": retargeting["unreachable_goal_detected"],
        "empty_contact_reports_missing": contact_metrics([], (0.0, 0.0), 0.125)["rms_slide_mps"] is None,
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise AssertionError("failed checks: " + ", ".join(failed))
    return list(checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = build_report()
    if args.self_test:
        report["self_test"] = {"status": "passed", "checks": verify(report)}
    payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_bytes(payload.encode("utf-8"))
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
