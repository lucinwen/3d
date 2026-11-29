"""Read the COLMAP text PINHOLE subset in the Lesson 29 synthetic fixture."""

import argparse
from dataclasses import dataclass
import json
from math import dist, isclose, isfinite, sqrt
from pathlib import Path

from reconstruction_metrics_lab import Pose, multiply, rmse, scale, transpose


@dataclass(frozen=True)
class CameraView:
    pose: Pose
    translation: tuple
    intrinsics: tuple
    observations: list


def records(file, keep_empty=False):
    lines = (line.strip() for line in file.read_text(encoding="ascii").splitlines())
    return [line for line in lines if not line.startswith("#") and (line or keep_empty)]


def hamilton_rotation(values):
    norm = sqrt(sum(component**2 for component in values))
    if not isclose(norm, 1.0, abs_tol=1e-6):
        raise ValueError("expected a unit Hamilton quaternion")
    w, x, y, z = (component / norm for component in values)
    return (
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
    )


def groups(fields, width):
    if len(fields) % width:
        raise ValueError("incomplete COLMAP keypoint or track")
    return (fields[start:start + width] for start in range(0, len(fields), width))


def compare(fixture):
    intrinsics = {}
    for row in records(fixture / "cameras.txt"):
        camera, model, width, height, *params = row.split()
        if model != "PINHOLE" or len(params) != 4 or int(width) <= 0 or int(height) <= 0:
            raise ValueError("this exercise accepts PINHOLE cameras only")
        intrinsics[int(camera)] = tuple(map(float, params))

    views = {}
    image_rows = records(fixture / "images.txt", keep_empty=True)
    for image_line, observations in groups(image_rows, 2):
        image, qw, qx, qy, qz, tx, ty, tz, camera, _name = image_line.split(maxsplit=9)
        rotation_wc = transpose(hamilton_rotation(tuple(map(float, (qw, qx, qy, qz)))))
        translation = tuple(map(float, (tx, ty, tz)))
        center = scale(multiply(rotation_wc, translation), -1)
        points = [(float(u), float(v), int(pid)) for u, v, pid in groups(observations.split(), 3)]
        views[int(image)] = CameraView(Pose(center, rotation_wc), translation, intrinsics[int(camera)], points)

    residuals, wrong_residuals = [], []
    consumed = set()
    for row in records(fixture / "points3D.txt"):
        pid, x, y, z, _r, _g, _b, _stored_error, *track = row.split()
        point = tuple(map(float, (x, y, z)))
        for image_id, index in groups(list(map(int, track)), 2):
            view = views[image_id]
            fx, fy, cx, cy = view.intrinsics
            points = view.observations
            key = (image_id, index)
            if not 0 <= index < len(points) or points[index][2] != int(pid) or key in consumed:
                raise ValueError(f"inconsistent track {pid}: image {image_id}, POINT2D_IDX {index}")
            consumed.add(key)
            measured = points[index][:2]
            wrong_pose = Pose(view.translation, view.pose.rotation_wc)
            for evaluated_pose, errors in ((view.pose, residuals), (wrong_pose, wrong_residuals)):
                xc, yc, zc = evaluated_pose.to_camera(point)
                if not all(map(isfinite, (xc, yc, zc))) or zc <= 0:
                    raise ValueError("projection requires finite positive camera depth")
                predicted = (fx * xc / zc + cx, fy * yc / zc + cy)
                errors.append(dist(measured, predicted))
    linked = {(image_id, index) for image_id, view in views.items()
              for index, (_u, _v, pid) in enumerate(view.observations) if pid != -1}
    if linked != consumed:
        raise ValueError("linked observations must match the track records")
    return {
        "center_by_image_in_m": {str(image_id): [round(value, 9) + 0.0 for value in view.pose.center]
                                 for image_id, view in views.items()},
        "linked_observations": len(residuals),
        "unlinked_keypoints": sum(
            pid == -1 for view in views.values() for _u, _v, pid in view.observations
        ),
        "reprojection_rmse_px": round(rmse(residuals), 9),
        "translation_as_center_rmse_px": round(rmse(wrong_residuals), 9),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(__file__).parent)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    report = compare(args.fixture)
    if args.self_test:
        assert report["linked_observations"] == 4
        assert report["unlinked_keypoints"] == 1
        assert report["center_by_image_in_m"]["27"] == [0.5, 0.0, 0.0]
        assert report["reprojection_rmse_px"] == 0
        expected_wrong = sqrt((100**2 + 75**2 + 200**2 + 150**2) / 4)
        assert isclose(report["translation_as_center_rmse_px"], expected_wrong)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
