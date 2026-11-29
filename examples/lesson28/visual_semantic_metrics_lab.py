"""Offline visual-metric and semantic-evidence lab on deterministic toy data."""

import argparse
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path


@dataclass(frozen=True)
class SemanticAnswer:
    question_id: str
    view_id: str
    expected: str
    observed: str
    critical: bool = False


def validate_image(image):
    if not image or not image[0] or any(len(row) != len(image[0]) for row in image):
        raise ValueError("image must be a non-empty rectangular H×W array")
    if any(not math.isfinite(value) or not 0 <= value <= 1 for row in image for value in row):
        raise ValueError("gray samples must be finite and in [0, 1]")
    return len(image), len(image[0])


def aligned_dimensions(reference, candidate):
    shape = validate_image(reference)
    if validate_image(candidate) != shape:
        raise ValueError("reference and candidate shapes must match")
    return shape


def psnr(reference, candidate, mask=None):
    if reference is None:
        return {"status": "missing_reference", "mse": None, "db": None, "samples": 0}
    height, width = aligned_dimensions(reference, candidate)
    if mask is not None and (
        len(mask) != height
        or any(len(row) != width for row in mask)
        or any(type(value) is not bool for row in mask for value in row)
    ):
        raise ValueError("mask must be an H×W Boolean array aligned with both images")
    errors = [
        (reference[y][x] - candidate[y][x]) ** 2
        for y in range(height)
        for x in range(width)
        if mask is None or mask[y][x]
    ]
    if not errors:
        return {"status": "empty_roi", "mse": None, "db": None, "samples": 0}
    mse = math.fsum(errors) / len(errors)
    if mse == 0:
        return {"status": "exact_match", "mse": 0.0, "db": None, "samples": len(errors)}
    return {"status": "ok", "mse": mse, "db": -10 * math.log10(mse), "samples": len(errors)}


def ssim_uniform(reference, candidate, window=3):
    """Average local SSIM using valid box windows, population moments and L=1."""
    if reference is None:
        return {"status": "missing_reference", "mean": None, "windows": 0}
    height, width = aligned_dimensions(reference, candidate)
    if window < 3 or window % 2 == 0 or window > min(height, width):
        raise ValueError("window must be odd, at least 3, and fit the image")
    c1, c2 = 0.01**2, 0.03**2
    count = window**2
    scores = []
    for y in range(height - window + 1):
        for x in range(width - window + 1):
            pairs = [
                (reference[yy][xx], candidate[yy][xx])
                for yy in range(y, y + window)
                for xx in range(x, x + window)
            ]
            mean_a = math.fsum(a for a, _ in pairs) / count
            mean_b = math.fsum(b for _, b in pairs) / count
            var_a = math.fsum((a - mean_a) ** 2 for a, _ in pairs) / count
            var_b = math.fsum((b - mean_b) ** 2 for _, b in pairs) / count
            cov = math.fsum((a - mean_a) * (b - mean_b) for a, b in pairs) / count
            luminance = (2 * mean_a * mean_b + c1) / (mean_a**2 + mean_b**2 + c1)
            structure = (2 * cov + c2) / (var_a + var_b + c2)
            scores.append(luminance * structure)
    return {"status": "ok", "mean": math.fsum(scores) / len(scores), "windows": len(scores)}


def cosine(a, b):
    if not a or len(a) != len(b) or not all(math.isfinite(value) for value in (*a, *b)):
        raise ValueError("cosine requires two equal-length finite vectors")
    norm_a, norm_b = math.hypot(*a), math.hypot(*b)
    if norm_a == 0 or norm_b == 0:
        raise ValueError("cosine is undefined for a zero-length vector")
    return math.fsum((x / norm_a) * (y / norm_b) for x, y in zip(a, b))


def summarize_semantic(answers):
    ids = {(item.view_id, item.question_id) for item in answers}
    if not answers or len(ids) != len(answers):
        raise ValueError("require unique question IDs within each view")
    if any(
        item.expected not in {"yes", "no"}
        or item.observed not in {"yes", "no", "unknown", "error"}
        for item in answers
    ):
        raise ValueError("invalid expected or observed answer")
    determinate = [item for item in answers if item.observed in {"yes", "no"}]
    correct = sum(item.expected == item.observed for item in determinate)
    critical_failures = [
        f"{item.view_id}/{item.question_id}"
        for item in determinate
        if item.critical and item.expected != item.observed
    ]
    critical_unresolved = [
        f"{item.view_id}/{item.question_id}"
        for item in answers
        if item.critical and item.observed in {"unknown", "error"}
    ]
    decision = "checklist_clear"
    if critical_unresolved:
        decision = "review"
    if critical_failures:
        decision = "fail"
    return {
        "decision": decision,
        "total": len(answers),
        "determinate": len(determinate),
        "correct": correct,
        "conditional_pass_rate": correct / len(determinate) if determinate else None,
        "determinate_coverage": len(determinate) / len(answers),
        "unknown": sum(item.observed == "unknown" for item in answers),
        "error": sum(item.observed == "error" for item in answers),
        "critical_failures": critical_failures,
        "critical_unresolved": critical_unresolved,
    }


def render_chair_icon(offset=0):
    image = [[0.25 for _ in range(16)] for _ in range(16)]
    patches = [(3, 5, 3, 9, 0.625), (4, 12, 8, 10, 0.75)]
    patches.extend((x, x + 1, 10, 13, 0.5) for x in (5, 10))
    for left, right, top, bottom, value in patches:
        for y in range(top, bottom):
            for x in range(left, right):
                image[y][x + offset] = value
    return image


def perturb(image, pixels):
    positions = set(pixels)
    return [
        [value + 0.125 if (y, x) in positions else value for x, value in enumerate(row)]
        for y, row in enumerate(image)
    ]


def demo_report():
    reference = render_chair_icon()
    mask = [[value != 0.25 for value in row] for row in reference]
    fixtures = {
        "aligned": reference,
        "shift_right_1px": render_chair_icon(offset=1),
        "same_error_flat": perturb(reference, [(6, 9), (6, 10), (7, 9), (7, 10)]),
        "same_error_feature": perturb(reference, [(8, 8), (8, 9), (9, 8), (9, 9)]),
    }
    answers = [
        SemanticAnswer("seat_visible", "front", "yes", "yes", critical=True),
        SemanticAnswer("contains_text", "front", "no", "no"),
        SemanticAnswer("back_support_connected", "rear", "yes", "unknown", critical=True),
        SemanticAnswer("four_legs_visible", "rear", "yes", "error"),
    ]
    return {
        "lab": "lesson28-visual-semantic-metrics",
        "scope": "synthetic_gray_images_and_manual_stub_predictions",
        "fixture": {"height": 16, "width": 16, "channels": 1, "sample_range": [0, 1]},
        "ssim_protocol": "3x3 valid uniform windows; population moments; L=1",
        "images": {
            name: {
                "psnr_full": psnr(reference, image),
                "psnr_reference_roi": psnr(reference, image, mask),
                "ssim_uniform": ssim_uniform(reference, image),
            }
            for name, image in fixtures.items()
        },
        "missing_reference_psnr": psnr(None, reference),
        "cosine_toy_vectors": {
            "source": "manually set vectors; no CLIP inference",
            "target_vs_aligned": cosine([1, 0, 0], [4, 3, 0]),
            "target_vs_orthogonal": cosine([1, 0, 0], [0, 1, 0]),
        },
        "semantic_stub": {
            "source": "hand-authored outcomes; no VLM inference",
            "answers": [asdict(item) for item in answers],
            "summary": summarize_semantic(answers),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="also write a UTF-8 JSON report")
    args = parser.parse_args()
    report = json.dumps(demo_report(), ensure_ascii=True, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(report, encoding="utf-8", newline="\n")
    print(report, end="")


if __name__ == "__main__":
    main()
