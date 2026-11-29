"""Synthetic fixtures for projection, scale gauge, pose, depth and view consistency."""

import argparse
from dataclasses import dataclass
import json
from math import acos, cos, degrees, dist, hypot, isclose, isfinite, radians, sin, sqrt
from pathlib import Path
from statistics import mean, median


IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
K = (160.0, 160.0, 320.0, 240.0)


def subtract(left, right):
    return tuple(a - b for a, b in zip(left, right))


def add(left, right):
    return tuple(a + b for a, b in zip(left, right))


def scale(vector, factor):
    return tuple(factor * item for item in vector)


def dot(left, right):
    return sum(a * b for a, b in zip(left, right))


def multiply(rotation, vector):
    return tuple(dot(row, vector) for row in rotation)


def transpose(rotation):
    return tuple(zip(*rotation))


def rmse(values):
    return sqrt(mean(value**2 for value in values)) if values else None


@dataclass(frozen=True)
class Pose:
    """Camera-to-world rotation and world-frame camera center."""

    center: tuple
    rotation_wc: tuple = IDENTITY

    def to_camera(self, point):
        return multiply(transpose(self.rotation_wc), subtract(point, self.center))

    def to_world(self, point):
        return add(multiply(self.rotation_wc, point), self.center)


def project(camera_point):
    x, y, z = camera_point
    if not all(isfinite(value) for value in camera_point) or z <= 0:
        raise ValueError("projection requires a finite, positive camera depth")
    fx, fy, cx, cy = K
    return fx * x / z + cx, fy * y / z + cy


def unproject(pixel, z):
    if not isfinite(z) or z <= 0:
        raise ValueError("unprojection requires a finite, positive z-depth")
    u, v = pixel
    fx, fy, cx, cy = K
    return (u - cx) * z / fx, (v - cy) * z / fy, z


def fit_fixed_axes(source, target):
    """Least-squares scale and translation with the axes already matched."""
    if len(source) != len(target) or len(source) < 2:
        raise ValueError("at least two paired anchors are required")
    src_mean = tuple(map(mean, zip(*source)))
    dst_mean = tuple(map(mean, zip(*target)))
    src = [subtract(point, src_mean) for point in source]
    dst = [subtract(point, dst_mean) for point in target]
    variance = sum(dot(point, point) for point in src)
    if variance <= 0:
        raise ValueError("anchor variance must be positive")
    factor = sum(dot(a, b) for a, b in zip(src, dst)) / variance
    if not isfinite(factor) or factor <= 0:
        raise ValueError("the fitted scale is invalid")
    return factor, subtract(dst_mean, scale(src_mean, factor))


def rotation_error_deg(expected, actual):
    trace = sum(dot(left, right) for left, right in zip(expected, actual))
    return degrees(acos(max(-1.0, min(1.0, (trace - 1) / 2))))


def positive(value):
    return value is not None and isfinite(value) and value > 0


def depth_report(expected, actual, factor):
    if len(expected) != len(actual):
        raise ValueError("depth arrays must share the evaluated pixel grid")
    eligible = sum(positive(z) for z in expected)
    paired = [(gt, pred * factor) for gt, pred in zip(expected, actual) if positive(gt) and positive(pred)]
    return {
        "eligible_gt": eligible,
        "measured": len(paired),
        "eligible_coverage": len(paired) / eligible if eligible else None,
        "mae_m": mean(abs(gt - pred) for gt, pred in paired) if paired else None,
        "rmse_m": rmse([gt - pred for gt, pred in paired]),
        "abs_rel": mean(abs(gt - pred) / gt for gt, pred in paired) if paired else None,
        "delta_lt_1_25": (
            mean(max(gt / pred, pred / gt) < 1.25 for gt, pred in paired) if paired else None
        ),
    }


def view_pair(source, target, pixel, source_z, sampled_target_z):
    """Receive an already sampled, eligible target depth for a known-visible surface."""
    world = source.to_world(unproject(pixel, source_z))
    mapped = target.to_camera(world)
    target_pixel = project(mapped)
    back_world = target.to_world(unproject(target_pixel, sampled_target_z))
    return {
        "relative_target_depth_error": abs(mapped[2] - sampled_target_z) / mapped[2],
        "roundtrip_error_px": dist(project(source.to_camera(back_world)), pixel),
    }


def run_fixture():
    cameras = [Pose(center) for center in ((0, 0, 0), (1, 0, 0), (0, 0.5, 0), (1, 0.5, 0))]
    gauge_shift = (6, -3, 9)
    model_cameras = [Pose(add(scale(pose.center, 3), gauge_shift)) for pose in cameras]
    world_points = [(0, 0, 4), (0.5, 0.25, 2), (0.75, -0.125, 5)]
    model_points = [add(scale(point, 3), gauge_shift) for point in world_points]
    gauge_error = [
        dist(project(camera.to_camera(point)), project(model_camera.to_camera(model_point)))
        for camera, model_camera in zip(cameras, model_cameras)
        for point, model_point in zip(world_points, model_points)
    ]
    actual_pixels = [project(cameras[-1].to_camera(point)) for point in world_points]
    independent_pixels = [actual_pixels[0], add(actual_pixels[1], (1.0, 2.0)), None]
    held_out_error = [
        dist(pred, observed)
        for pred, observed in zip(actual_pixels, independent_pixels) if observed is not None
    ]

    reference_centers = [camera.center for camera in cameras]
    model_centers = [camera.center for camera in model_cameras]
    factor, translation = fit_fixed_axes(model_centers[:3], reference_centers[:3])
    held_out_center = add(scale(model_centers[-1], factor), translation)
    drifted_center = add(scale(add(model_centers[-1], (0.3, 0.0, 0.0)), factor), translation)
    angle = radians(5.0)
    rotated = (
        (cos(angle), -sin(angle), 0),
        (sin(angle), cos(angle), 0),
        (0, 0, 1),
    )
    ray = project(cameras[0].to_camera(world_points[0]))
    return {
        "experiment": "deterministic synthetic pinhole fixture",
        "gauge_reprojection": {
            "observation_count": len(gauge_error),
            "max_shift_px": max(gauge_error),
            "reference_depth_m": 4,
            "model_depth_in_reconstruction_units": 12,
        },
        "held_out_observations": {
            "collectible_tracks": 3,
            "observed": len(held_out_error),
            "median_px": median(held_out_error),
            "rmse_px": rmse(held_out_error),
            "max_px": max(held_out_error),
        },
        "pose": {
            "fit_camera_count": 3,
            "evaluation_camera_count": 1,
            "fitted_scale_to_m": factor,
            "translation_in_reference_frame_m": translation,
            "held_out_center_error_m": dist(held_out_center, reference_centers[-1]),
            "held_out_center_error_with_drift_m": dist(drifted_center, reference_centers[-1]),
            "rotation_error_deg": rotation_error_deg(IDENTITY, rotated),
        },
        "depth": depth_report((2.0, 4.0, 6.0, None), (6.0, 12.6, None, 30.0), factor),
        "view_pair_matching_depth": view_pair(cameras[0], cameras[1], ray, 4.0, 4.0),
        "view_pair_biased_depth": view_pair(cameras[0], cameras[1], ray, 4.0, 4.4),
    }


def self_test(result):
    gauge = result["gauge_reprojection"]
    assert gauge["observation_count"] == 12 and gauge["max_shift_px"] < 1e-10
    held_out = result["held_out_observations"]
    assert held_out["observed"] == 2 and isclose(held_out["max_px"], hypot(1.0, 2.0))
    pose = result["pose"]
    assert isclose(pose["fitted_scale_to_m"], 1 / 3)
    assert pose["held_out_center_error_m"] < 1e-12
    assert isclose(pose["held_out_center_error_with_drift_m"], 0.1)
    assert isclose(pose["rotation_error_deg"], 5.0)
    depth = result["depth"]
    assert depth["measured"] == 2 and depth["eligible_gt"] == 3
    assert isclose(depth["eligible_coverage"], 2 / 3)
    assert isclose(depth["mae_m"], 0.1) and isclose(depth["abs_rel"], 0.025)
    assert depth_report((2.0,), (float("nan"),), 1.0)["rmse_m"] is None
    assert result["view_pair_matching_depth"]["roundtrip_error_px"] == 0
    assert isclose(result["view_pair_biased_depth"]["relative_target_depth_error"], 0.1)
    assert isclose(result["view_pair_biased_depth"]["roundtrip_error_px"], 40 / 11)
    for invalid in ((0, 0, -1), (0, 0, 0), (0, 0, float("inf"))):
        try:
            project(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid projection succeeded")
    try:
        fit_fixed_axes([(1, 0, 0)] * 2, [(1, 0, 0), (2, 0, 0)])
    except ValueError:
        pass
    else:
        raise AssertionError("degenerate anchors were accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    result = run_fixture()
    if options.self_test:
        self_test(result)
    report = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if options.output:
        options.output.write_text(report, encoding="utf-8", newline="\n")
    print(report, end="")


if __name__ == "__main__":
    main()
