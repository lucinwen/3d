"""Evaluate synthetic run records against a frozen benchmark protocol."""

import argparse
import hashlib
import json
import math
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import fmean


@dataclass(frozen=True)
class Case:
    case_id: str
    family: str
    slice_id: str
    split: str
    has_geometry_gt: bool


@dataclass(frozen=True)
class Result:
    case_id: str
    seed: int
    status: str
    error_mm: float | None = None


CASES = (
    Case("training-stand", "family-train", "ordinary", "train", True),
    Case("chair-front", "family-chair", "ordinary", "test", True),
    Case("chair-side", "family-chair", "ordinary", "test", True),
    Case("thin-frame", "family-thin", "thin", "test", True),
    Case("reflective", "family-reflective", "reflective", "test", True),
    Case("field-photo", "family-field", "field-no-gt", "test", False),
)
SEEDS = (7, 17)
THRESHOLD_MM = 4.0
BASELINE = (
    Result("chair-front", 7, "valid", 2),
    Result("chair-front", 17, "valid", 3),
    Result("chair-side", 7, "valid", 3),
    Result("chair-side", 17, "valid", 4),
    Result("thin-frame", 7, "valid", 6),
    Result("thin-frame", 17, "valid", 7),
    Result("reflective", 7, "valid", 3),
    Result("reflective", 17, "timeout"),
    Result("field-photo", 7, "valid"),
    Result("field-photo", 17, "invalid_output"),
)
CANDIDATE = (
    Result("chair-front", 7, "valid", 1),
    Result("chair-front", 17, "valid", 2),
    Result("chair-side", 7, "valid", 2),
    Result("chair-side", 17, "timeout"),
    Result("thin-frame", 7, "valid", 3),
    Result("thin-frame", 17, "valid", 4),
    Result("reflective", 7, "evaluator_error"),
    Result("reflective", 17, "valid", 6),
    Result("field-photo", 7, "valid"),
)
RUN_STATUSES = {"valid", "timeout", "invalid_output", "evaluator_error"}


def protocol_digest(cases):
    protocol = {
        "protocol_version": "toy-object-reconstruction/1",
        "frozen_cases": [asdict(case) for case in sorted(cases, key=lambda row: row.case_id)],
        "seed_schedule": SEEDS,
        "geometry_gate": {"operator": "<=", "threshold_mm": THRESHOLD_MM},
        "geometry_coordinate_system": "right-handed, +Z up, +Y forward, metres",
        "alignment": "known calibration transform only; no per-model post-hoc alignment",
        "timeout_seconds": 60,
        "max_attempts": 1,
        "selection_rule": "single output per scheduled seed",
        "aggregation": "per-attempt plus per-family equal weighting, separate GT and no-GT",
    }
    payload = json.dumps(protocol, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return protocol, hashlib.sha256(payload.encode("utf-8")).hexdigest()


def planned_tests(cases):
    case_ids = set()
    family_split = {}
    tests = {}
    for case in cases:
        if case.case_id in case_ids:
            raise ValueError(f"repeated case ID: {case.case_id}")
        if case.split not in {"train", "validation", "test"}:
            raise ValueError(f"unknown split: {case.split}")
        owner = family_split.setdefault(case.family, case.split)
        if owner != case.split:
            raise ValueError(f"family split leakage: {case.family}")
        case_ids.add(case.case_id)
        if case.split == "test":
            tests[case.case_id] = case
    if not tests:
        raise ValueError("no planned test cases")
    return tests


def classify(tests, results):
    by_key = {}
    for result in results:
        key = (result.case_id, result.seed)
        if result.case_id not in tests or result.seed not in SEEDS:
            raise ValueError(f"unplanned run: {key}")
        if key in by_key:
            raise ValueError(f"duplicate run: {key}")
        if result.status not in RUN_STATUSES:
            raise ValueError(f"unknown result status: {result.status}")
        is_measured = result.status == "valid" and tests[result.case_id].has_geometry_gt
        if is_measured and (
            result.error_mm is None or not math.isfinite(result.error_mm) or result.error_mm < 0
        ):
            raise ValueError(f"invalid geometry measurement: {key}")
        if not is_measured and result.error_mm is not None:
            raise ValueError(f"unexpected geometry measurement: {key}")
        if result.status == "evaluator_error" and not tests[result.case_id].has_geometry_gt:
            raise ValueError(f"unexpected geometry evaluator error: {key}")
        by_key[key] = result

    for case in sorted(tests.values(), key=lambda row: row.case_id):
        for seed in SEEDS:
            result = by_key.get((case.case_id, seed))
            outcome = result.status if result else "missing"
            error_mm = result.error_mm if result else None
            valid_output = outcome in {"valid", "evaluator_error"}
            if not case.has_geometry_gt:
                geometry_state = "not_applicable"
            elif outcome == "missing":
                geometry_state = "run_unknown"
            elif not valid_output:
                geometry_state = "no_valid_output"
            elif outcome == "evaluator_error":
                geometry_state = "unmeasured"
            else:
                geometry_state = "pass" if error_mm <= THRESHOLD_MM else "fail"
            yield {
                "case_id": case.case_id,
                "family": case.family,
                "slice": case.slice_id,
                "seed": seed,
                "outcome": outcome,
                "valid_output": valid_output,
                "geometry_state": geometry_state,
                "geometry_error_mm": error_mm,
            }


def summarize(rows):
    counts = Counter(row["geometry_state"] for row in rows)
    metrics = [row["geometry_error_mm"] for row in rows if row["geometry_error_mm"] is not None]
    return {
        "planned": len(rows),
        "valid_outputs": sum(row["valid_output"] for row in rows),
        "run_outcomes": dict(Counter(row["outcome"] for row in rows)),
        "eligible_geometry": len(rows) - counts["not_applicable"],
        "measured_geometry": len(metrics),
        "known_geometry_passes": counts["pass"],
        "geometry_states": dict(counts),
        "mean_measured_error_mm": fmean(metrics) if metrics else None,
    }


def aggregate(rows, by):
    buckets = {}
    for row in rows:
        buckets.setdefault(row[by], []).append(row)
    return {key: summarize(bucket) for key, bucket in sorted(buckets.items())}


def evaluate(cases, results):
    rows = list(classify(planned_tests(cases), results))
    return {
        "rows": rows,
        "overall": summarize(rows),
        "by_slice": aggregate(rows, "slice"),
        "by_family": aggregate(rows, "family"),
    }


def make_report():
    protocol, fingerprint = protocol_digest(CASES)
    models = {"baseline": evaluate(CASES, BASELINE), "candidate": evaluate(CASES, CANDIDATE)}
    family_rates = {}
    for label, scored in models.items():
        family_rates[label] = {
            family: summary["known_geometry_passes"] / summary["eligible_geometry"]
            for family, summary in scored["by_family"].items()
            if summary["eligible_geometry"]
        }
    differences = {
        family: family_rates["candidate"][family] - value
        for family, value in family_rates["baseline"].items()
    }
    return {
        "schema_version": "benchmark-lab/1",
        "synthetic": True,
        "protocol": protocol,
        "protocol_sha256": fingerprint,
        "models": models,
        "paired_family_known_pass_rate_delta": differences,
        "equal_family_mean_known_pass_rate_delta": fmean(differences.values()),
        "interpretation": "Unmeasured geometry prevents a conclusive quality comparison; the known-pass view is a lower bound.",
    }


def expect_rejected(cases, results, fragment):
    try:
        evaluate(cases, results)
    except ValueError as error:
        assert fragment in str(error), str(error)
    else:
        raise AssertionError(f"expected failure containing {fragment!r}")


def self_test(report):
    baseline = report["models"]["baseline"]["overall"]
    candidate = report["models"]["candidate"]["overall"]
    assert baseline["planned"] == candidate["planned"] == 10
    assert baseline["valid_outputs"] == candidate["valid_outputs"] == 8
    assert baseline["eligible_geometry"] == candidate["eligible_geometry"] == 8
    assert baseline["measured_geometry"] == 7 and candidate["measured_geometry"] == 6
    assert baseline["known_geometry_passes"] == candidate["known_geometry_passes"] == 5
    assert candidate["run_outcomes"]["missing"] == 1
    assert candidate["geometry_states"]["unmeasured"] == 1
    assert candidate["geometry_states"]["not_applicable"] == 2
    assert report["models"]["candidate"]["by_slice"]["field-no-gt"]["mean_measured_error_mm"] is None
    assert math.isclose(report["equal_family_mean_known_pass_rate_delta"], 1 / 12)
    assert protocol_digest(CASES)[1] == protocol_digest(tuple(reversed(CASES)))[1]
    assert protocol_digest(CASES)[1] != protocol_digest(CASES[:-1])[1]
    without_run = tuple(row for row in BASELINE if (row.case_id, row.seed) != ("chair-front", 7))
    missing = next(row for row in classify(planned_tests(CASES), without_run)
                   if (row["case_id"], row["seed"]) == ("chair-front", 7))
    assert missing["geometry_state"] == "run_unknown" and missing["outcome"] == "missing"
    expect_rejected(CASES + (Case("variant", "family-chair", "ordinary", "train", True),), (), "family split leakage")
    expect_rejected(CASES, BASELINE + BASELINE[:1], "duplicate run")
    expect_rejected(CASES, (Result("field-photo", 7, "valid", 0),), "unexpected geometry measurement")
    expect_rejected(CASES, (Result("chair-front", 7, "valid", float("nan")),), "invalid geometry measurement")
    expect_rejected(CASES, (Result("chair-front", 99, "valid", 0),), "unplanned run")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="also write the deterministic report to this path")
    parser.add_argument("--self-test", action="store_true", help="run checks before emitting the report")
    args = parser.parse_args()
    report = make_report()
    if args.self_test:
        self_test(report)
    content = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(content, encoding="utf-8", newline="\n")
    print(content, end="")


if __name__ == "__main__":
    main()
