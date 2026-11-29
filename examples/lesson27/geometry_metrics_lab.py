"""Reference implementation for deterministic synthetic geometry fixtures."""

import argparse
import json
import math
import statistics
from dataclasses import dataclass
from pathlib import Path

Vec3 = tuple[float, float, float]
Cell = tuple[int, int, int]


@dataclass(frozen=True)
class Sample:
    position: Vec3
    normal: Vec3


@dataclass(frozen=True)
class Grid:
    frame: str
    origin_mm: Vec3
    pitch_mm: float
    shape_xyz: Cell


def unit(vector: Vec3) -> Vec3:
    if len(vector) != 3 or not all(math.isfinite(value) for value in vector):
        raise ValueError("Normals must be finite three-dimensional vectors")
    norm = math.hypot(*vector)
    if norm == 0 or not math.isfinite(norm):
        raise ValueError("Normals must have a finite, nonzero length")
    return tuple(value / norm for value in vector)


def validate_samples(samples: tuple[Sample, ...]) -> list[Vec3]:
    for sample in samples:
        if len(sample.position) != 3 or not all(math.isfinite(value) for value in sample.position):
            raise ValueError("Positions must be finite three-dimensional vectors")
    return [unit(sample.normal) for sample in samples]


def directed_matches(source, target, source_normals, target_normals):
    distances, cosines = [], []
    for sample, normal in zip(source, source_normals, strict=True):
        distance, index = min(
            (math.dist(sample.position, other.position), index)
            for index, other in enumerate(target)
        )
        if not math.isfinite(distance):
            raise ValueError("Nearest-neighbor distance is not finite")
        cosine = sum(left * right for left, right in zip(normal, target_normals[index], strict=True))
        distances.append(distance)
        cosines.append(min(1.0, max(-1.0, cosine)))
    return distances, cosines


def nearest_rank(values: list[float], quantile: float) -> float:
    return sorted(values)[math.ceil(quantile * len(values)) - 1]


def geometric_metrics(
    prediction: tuple[Sample, ...],
    reference: tuple[Sample, ...] | None,
    threshold_mm: float,
) -> dict:
    if not math.isfinite(threshold_mm) or threshold_mm <= 0:
        raise ValueError("Threshold must be finite and positive")
    if reference is None:
        return {"status": "not_evaluable", "reason": "reference_absent", "metrics": None}
    if not prediction or not reference:
        reason = "prediction_empty" if not prediction else "reference_empty"
        return {"status": "not_evaluable", "reason": reason, "metrics": None}

    prediction_normals = validate_samples(prediction)
    reference_normals = validate_samples(reference)
    pred_dist, pred_cos = directed_matches(prediction, reference, prediction_normals, reference_normals)
    ref_dist, ref_cos = directed_matches(reference, prediction, reference_normals, prediction_normals)
    precision = sum(distance < threshold_mm for distance in pred_dist) / len(pred_dist)
    recall = sum(distance < threshold_mm for distance in ref_dist) / len(ref_dist)
    harmonic = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    pred_mean, ref_mean = statistics.mean(pred_dist), statistics.mean(ref_dist)
    return {
        "status": "evaluated",
        "predicted_samples": len(prediction),
        "reference_samples": len(reference),
        "metrics": {
            "mean_pred_to_ref_mm": pred_mean,
            "mean_ref_to_pred_mm": ref_mean,
            "chamfer_mean_l2_mm": (pred_mean + ref_mean) / 2,
            "chamfer_mean_squared_l2_mm2": (
                statistics.mean(distance * distance for distance in pred_dist)
                + statistics.mean(distance * distance for distance in ref_dist)
            ) / 2,
            "precision": precision,
            "recall": recall,
            "f_score": harmonic,
            "hausdorff_max_mm": max(max(pred_dist), max(ref_dist)),
            "hausdorff_max_directed_p95_mm": max(
                nearest_rank(pred_dist, 0.95), nearest_rank(ref_dist, 0.95)
            ),
            "normal_consistency_oriented": (statistics.mean(pred_cos) + statistics.mean(ref_cos)) / 2,
            "normal_consistency_unoriented": (
                statistics.mean(map(abs, pred_cos)) + statistics.mean(map(abs, ref_cos))
            ) / 2,
        },
    }


def occupancy_iou(prediction: set[Cell], reference: set[Cell], pred_grid: Grid, ref_grid: Grid) -> dict:
    if pred_grid != ref_grid:
        raise ValueError("Occupancy requires identical grid frame, origin, pitch and shape")
    if (
        not math.isfinite(pred_grid.pitch_mm) or pred_grid.pitch_mm <= 0
        or len(pred_grid.origin_mm) != 3
        or not all(math.isfinite(value) for value in pred_grid.origin_mm)
        or len(pred_grid.shape_xyz) != 3
        or not all(type(size) is int and size > 0 for size in pred_grid.shape_xyz)
    ):
        raise ValueError("Invalid grid geometry")
    union_cells = prediction | reference
    for cell in union_cells:
        if len(cell) != 3 or any(
            type(index) is not int or not 0 <= index < size
            for index, size in zip(cell, pred_grid.shape_xyz, strict=True)
        ):
            raise ValueError(f"Invalid occupied cell: {cell}")
    union = len(union_cells)
    intersection = len(prediction & reference)
    return {
        "status": "evaluated" if union else "not_evaluable",
        "intersection_cells": intersection,
        "union_cells": union,
        "iou": intersection / union if union else None,
    }


def fixture_samples(normal: Vec3 = (0.0, 0.0, 1.0)) -> tuple[Sample, ...]:
    return tuple(Sample((float(x), 0.0, 0.0), normal) for x in range(21))


def build_report() -> dict:
    reference = fixture_samples()
    outlier = Sample((30.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    grid = Grid("canonical_xyz", (0.0, 0.0, 0.0), 1.0, (4, 1, 1))
    cases = {
        "identical": (reference, reference),
        "missing_tail": (reference[:11], reference),
        "single_outlier": (reference + (outlier,), reference),
        "repeated_outlier": (reference + (outlier,) * 8, reference),
        "flipped_normals": (fixture_samples((0.0, 0.0, -1.0)), reference),
        "no_reference": (reference, None),
        "empty_prediction": ((), reference),
    }
    return {
        "report_kind": "deterministic_synthetic_teaching_fixture",
        "protocol": {
            "id": "lesson27.geometry.v1",
            "frame": grid.frame,
            "coordinates": "XYZ points prealigned in the same frame",
            "length_unit": "mm",
            "distance": "Euclidean",
            "alignment": "none; prealigned coordinates",
            "sampling": "deterministic hand-specified samples",
            "threshold_mm": 1.0,
            "threshold_comparison": "distance < threshold",
            "chamfer_bidirectional_reduction": "average of directed means",
            "p95": "nearest-rank quantile per direction, then maximum",
            "normal_ties": "lowest target sample index",
            "normal_match_gate": "none for the teaching fixture",
        },
        "surface_cases": {
            name: geometric_metrics(prediction, truth, 1.0)
            for name, (prediction, truth) in cases.items()
        },
        "grid_case": {
            "origin_mm": grid.origin_mm,
            "pitch_mm": grid.pitch_mm,
            "shape_xyz": grid.shape_xyz,
            "occupied_prediction": [[0, 0, 0], [1, 0, 0], [2, 0, 0]],
            "occupied_reference": [[1, 0, 0], [2, 0, 0], [3, 0, 0]],
            "result": occupancy_iou(
                {(0, 0, 0), (1, 0, 0), (2, 0, 0)}, {(1, 0, 0), (2, 0, 0), (3, 0, 0)}, grid, grid
            ),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write JSON to a file instead of stdout")
    arguments = parser.parse_args()
    report = json.dumps(build_report(), indent=2, allow_nan=False) + "\n"
    if arguments.output is None:
        print(report, end="")
    else:
        arguments.output.write_text(report, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
