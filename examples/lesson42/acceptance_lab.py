"""Evaluate a small synthetic, version-bound TA acceptance contract."""

import argparse
from dataclasses import dataclass
import hashlib
import json
from math import isfinite
from pathlib import Path


CONTEXT = "teaching-target/arena/v4/locked-resolution"


@dataclass(frozen=True)
class Rule:
    metric: str
    maximum: float
    layer: str
    required: bool = True


@dataclass(frozen=True)
class Evidence:
    value: float
    asset_sha256: str
    scope: str
    observer: str


RULES = (
    Rule("broken_dependencies", 0, "import"),
    Rule("invalid_skin_vertices", 0, "asset"),
    Rule("failed_action_checks", 0, "runtime"),
    Rule("frame_p95_ms", 16.7, "runtime"),
    Rule("material_slots", 4, "asset", False),
)


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def evaluate(asset_sha256, profile, rules, by_metric):
    metrics = {rule.metric for rule in rules}
    if len(metrics) != len(rules) or not all(isfinite(rule.maximum) and rule.maximum >= 0 for rule in rules):
        raise ValueError("invalid rule contract")
    if set(by_metric) - metrics:
        raise ValueError("unknown metric in evidence")
    results = {}
    needed = [rule for rule in rules if rule.required]
    for rule in rules:
        evidence = by_metric.get(rule.metric)
        state = "UNMEASURED"
        reason = "no matching evidence"
        if evidence:
            expected_scope = profile if rule.layer == "runtime" else "static-or-import"
            if evidence.asset_sha256 != asset_sha256 or evidence.scope != expected_scope:
                reason = "evidence binding differs from asset or environment"
            elif not evidence.observer or not isfinite(evidence.value) or evidence.value < 0:
                reason = "invalid value or missing observer"
            elif evidence.value > rule.maximum:
                state, reason = ("FAIL", "threshold exceeded") if rule.required else ("WARN", "advisory threshold exceeded")
            else:
                state, reason = "PASS", ""
        results[rule.metric] = {"state": state, "reason": reason, "layer": rule.layer, "required": rule.required,
                                "value": evidence.value if evidence and state != "UNMEASURED" else None}
    states = {results[rule.metric]["state"] for rule in needed}
    disposition = "BLOCK" if "FAIL" in states else "REVIEW" if "UNMEASURED" in states else "PASS"
    verified = sum(results[rule.metric]["state"] in {"PASS", "FAIL"} for rule in needed)
    return {"asset_sha256": asset_sha256, "profile": profile, "disposition": disposition,
            "hard_rules_verified": verified, "hard_rules_total": len(needed), "rules": results}


def measurement(asset, *, skin_errors=0, frame=15.8, slots=3, target=CONTEXT):
    return {
        "broken_dependencies": Evidence(0, asset, "static-or-import", "fixture-import"),
        "invalid_skin_vertices": Evidence(skin_errors, asset, "static-or-import", "fixture-static"),
        "failed_action_checks": Evidence(0, asset, target, "fixture-action-list"),
        "frame_p95_ms": Evidence(frame, asset, target, "fixture-frame-summary"),
        "material_slots": Evidence(slots, asset, "static-or-import", "fixture-static"),
    }


def demo():
    clean, over, mismatch, warning = [digest(name) for name in ("clean", "over", "mismatch", "warning")]
    wrong_build = measurement(mismatch, target="editor-preview/sample")
    scenarios = {
        "normal": evaluate(clean, CONTEXT, RULES, measurement(clean)),
        "blocks_runtime_over_budget": evaluate(over, CONTEXT, RULES, measurement(over, frame=19.8)),
        "wrong_environment_is_evidence_gap": evaluate(mismatch, CONTEXT, RULES, wrong_build),
        "warning_only": evaluate(warning, CONTEXT, RULES, measurement(warning, slots=5)),
        "known_failure_with_other_evidence_missing": evaluate(over, CONTEXT, RULES, {"invalid_skin_vertices": measurement(over, skin_errors=3)["invalid_skin_vertices"]}),
    }
    return {"fixture": "invented QA evidence only", "scenarios": scenarios,
            "limitations": "No game asset, Unreal build, target hardware or profiler was executed."}


def self_test(report):
    a = report["scenarios"]
    assert a["normal"]["disposition"] == "PASS"
    assert a["blocks_runtime_over_budget"]["disposition"] == "BLOCK"
    assert a["wrong_environment_is_evidence_gap"]["disposition"] == "REVIEW"
    assert a["wrong_environment_is_evidence_gap"]["hard_rules_verified"] == 2
    assert a["wrong_environment_is_evidence_gap"]["rules"]["frame_p95_ms"]["value"] is None
    assert a["warning_only"]["disposition"] == "PASS"
    assert a["warning_only"]["rules"]["material_slots"]["state"] == "WARN"
    assert a["known_failure_with_other_evidence_missing"]["disposition"] == "BLOCK"
    asset = digest("fresh")
    stale = {"broken_dependencies": Evidence(0, digest("stale"), "static-or-import", "fixture")}
    assert evaluate(asset, CONTEXT, RULES, stale)["rules"]["broken_dependencies"]["state"] == "UNMEASURED"
    nan = {"broken_dependencies": Evidence(float("nan"), asset, "static-or-import", "fixture")}
    assert evaluate(asset, CONTEXT, RULES, nan)["rules"]["broken_dependencies"]["value"] is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = demo()
    if args.self_test:
        self_test(report)
    out = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(out, encoding="utf-8", newline="\n")
    print(out, end="")


if __name__ == "__main__":
    main()
