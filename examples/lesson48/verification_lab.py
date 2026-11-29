"""Measure a version-bound, synthetic point-transform requirement."""

import argparse
from copy import deepcopy
import hashlib
import json
from math import dist, isfinite
from pathlib import Path


INPUT = {
    "units": "cm", "frame": "rhs-y-up-x-right",
    "points": {"p0": [0, 0, 0], "p1": [100, 0, 100], "p2": [0, 200, 0]},
}
EXPECTED = {"p0": [0.0, 0.0, 0.0], "p1": [1.0, -1.0, 0.0], "p2": [0.0, 0.0, 2.0]}
CONTRACT = {"version": "point-migration-v1", "source_units": "cm", "target_units": "m",
            "target_frame": "rhs-z-up-x-right", "position_tolerance_m": 0.001}


def digest(document):
    packed = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(packed.encode("ascii")).hexdigest()


def valid_points(data):
    return (isinstance(data, dict) and len(data) > 0
            and all(isinstance(key, str) and isinstance(point, list) and len(point) == 3
                    and all(type(x) in {int, float} and isfinite(x) for x in point)
                    for key, point in data.items()))


def try_digest(document):
    try:
        return digest(document)
    except (TypeError, ValueError):
        return None


def inspect(source, candidate):
    rows = []
    rule = CONTRACT["version"]
    source_sha = try_digest(source)
    candidate_sha = try_digest(candidate)

    def collect(rule_id, status, **evidence):
        rows.append({"rule_id": rule_id, "status": status, "evidence": evidence})

    if not isinstance(source, dict) or not source_sha or not valid_points(source.get("points")):
        collect("preflight", "MISSING_OR_INVALID", message="source and original point set are required")
    elif source_sha != digest(INPUT):
        collect("preflight", "MISSING_OR_INVALID", message="independent reference is only bound to frozen fixture")
    else:
        collect("preflight", "PASS", source_sha256=source_sha)
    if rows[-1]["status"] != "PASS":
        collect("postconditions", "NOT_RUN", reason="precondition failed")
        return {"contract": rule, "decision": "REVIEW", "candidate_sha256": candidate_sha, "rows": rows}
    if not isinstance(candidate, dict) or not candidate_sha or not valid_points(candidate.get("points")):
        collect("output-shape", "FAIL", reason="finite points and candidate are required")
        return {"contract": rule, "decision": "BLOCK", "candidate_sha256": candidate_sha, "rows": rows}
    collect("output-shape", "PASS", points=len(candidate["points"]))
    correct_binding = candidate.get("parent_sha256") == source_sha
    correct_frame = candidate.get("units") == CONTRACT["target_units"] and candidate.get("frame") == CONTRACT["target_frame"]
    collect("parent-digest", "PASS" if correct_binding else "FAIL", expected=source_sha, observed=candidate.get("parent_sha256"))
    collect("frame-unit", "PASS" if correct_frame else "FAIL", units=candidate.get("units"), frame=candidate.get("frame"))
    same_ids = set(candidate["points"]) == set(EXPECTED)
    collect("stable-identity", "PASS" if same_ids else "FAIL",
            missing=sorted(set(EXPECTED) - set(candidate["points"])),
            unexpected=sorted(set(candidate["points"]) - set(EXPECTED)))
    if correct_binding and correct_frame and same_ids:
        by_point = {key: dist(candidate["points"][key], EXPECTED[key]) for key in sorted(EXPECTED)}
        maximum = max(by_point.values())
        threshold = CONTRACT["position_tolerance_m"]
        collect("landmark-regression", "PASS" if maximum <= threshold else "FAIL",
                value_m=maximum, tolerance_m=threshold, per_point_m=by_point, reference_sha256=digest(EXPECTED))
    else:
        collect("landmark-regression", "NOT_RUN", reason="frame, provenance, or identity precondition did not hold")
    decision = "BLOCK" if any(row["status"] == "FAIL" for row in rows) else "PASS"
    return {"contract": rule, "decision": decision, "candidate_sha256": candidate_sha, "rows": rows}


def demo():
    valid = {"units": "m", "frame": CONTRACT["target_frame"], "parent_sha256": digest(INPUT), "points": deepcopy(EXPECTED)}
    offset = deepcopy(valid)
    offset["points"]["p1"][1] = -0.98
    old_revision = deepcopy(valid)
    old_revision["parent_sha256"] = digest({"older": True})
    return {"fixture": "3 synthetic 3D points with independent expected coordinates",
            "valid": inspect(INPUT, valid), "offset": inspect(INPUT, offset),
            "wrong_parent": inspect(INPUT, old_revision), "no_source": inspect(None, valid),
            "limits": "No actual asset formats, tools, rendered output or production thresholds validated."}


def self_test(report):
    assert report["valid"]["decision"] == "PASS"
    assert report["offset"]["decision"] == "BLOCK" and report["offset"]["rows"][-1]["evidence"]["value_m"] > .019
    assert report["wrong_parent"]["rows"][-1]["status"] == "NOT_RUN"
    assert report["no_source"]["decision"] == "REVIEW" and report["no_source"]["rows"][-1]["status"] == "NOT_RUN"
    invalid = {"points": {"p0": [float("nan"), 0, 0]}}
    assert inspect(INPUT, invalid)["decision"] == "BLOCK"
    assert inspect(INPUT, invalid)["candidate_sha256"] is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = demo()
    if args.self_test:
        self_test(report)
    data = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(data, encoding="utf-8", newline="\n")
    print(data, end="")


if __name__ == "__main__":
    main()
