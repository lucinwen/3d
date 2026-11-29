"""Illustrate scope-, revision-, actor-, and time-bound approval using fake records."""

import argparse
from dataclasses import asdict, dataclass, replace
import hashlib
import json
from pathlib import Path


DIRECTORY = {
    "ta-1": {"quality_reviewer"}, "owner-1": {"release_owner"},
    "dual-role": {"quality_reviewer", "release_owner"}, "outsider": set(),
}
REQUIRED = {"quality_reviewer", "release_owner"}


@dataclass(frozen=True)
class Candidate:
    task: str
    artifact: str
    destination: str
    action: str
    evidence_set: str
    policy: str


@dataclass(frozen=True)
class Decision:
    reviewer: str
    role: str
    candidate_hash: str
    outcome: str
    recorded_at: int
    expires_at: int
    reason: str


def identity(candidate):
    text = json.dumps(asdict(candidate), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def trigger(*, restricted, hard_fail, uncertain):
    if hard_fail:
        return "STOP_FOR_REPAIR"
    if restricted or uncertain:
        return "REQUEST_REVIEW"
    return "ELIGIBLE_FOR_POLICY_CHECK"


def gate(candidate, decisions, now, *, hard_evidence_passes=True):
    current = identity(candidate)
    by_role = {role: set() for role in REQUIRED}
    audit = []
    block = False
    for decision in decisions:
        if (decision.candidate_hash != current or decision.role not in REQUIRED
                or decision.role not in DIRECTORY.get(decision.reviewer, set())):
            state = "wrong_candidate_or_authority"
        elif not decision.recorded_at <= now < decision.expires_at:
            state = "out_of_time_window"
        elif not decision.reason.strip() or decision.outcome not in {"APPROVE", "REJECT"}:
            state = "invalid_decision"
        elif decision.outcome == "REJECT":
            state = "counted_rejection"
            block = True
        else:
            state = "counted_approval"
            by_role[decision.role].add(decision.reviewer)
        audit.append({"reviewer": decision.reviewer, "role": decision.role, "state": state})
    members = any(quality != owner for quality in by_role["quality_reviewer"] for owner in by_role["release_owner"])
    if block or not hard_evidence_passes:
        disposition = "BLOCK"
    elif members:
        disposition = "APPROVED_CONTRACT"
    else:
        disposition = "WAIT_FOR_APPROVAL"
    return {"disposition": disposition, "candidate_hash": current, "decision_audit": audit,
            "release_executed": False}


def demo():
    candidate = Candidate("toy-50", "mesh-v1", "training-sandbox", "register_candidate", "evidence-v1", "review-v1")
    bound = identity(candidate)
    valid = [Decision("ta-1", "quality_reviewer", bound, "APPROVE", 10, 40, "static scope reviewed"),
             Decision("owner-1", "release_owner", bound, "APPROVE", 11, 40, "local target reviewed")]
    dual = [replace(valid[0], reviewer="dual-role"), replace(valid[1], reviewer="dual-role")]
    rejected = valid + [replace(valid[0], outcome="REJECT", reason="critical requirement not met")]
    return {"policy_trigger": {"low_confidence": trigger(restricted=False, hard_fail=False, uncertain=True),
                               "detected_hard_fail": trigger(restricted=False, hard_fail=True, uncertain=False)},
            "current": gate(candidate, valid, 12),
            "revised_asset": gate(replace(candidate, artifact="mesh-v2"), valid, 12),
            "changed_destination": gate(replace(candidate, destination="another-sandbox"), valid, 12),
            "expired": gate(candidate, valid, 40),
            "single_signer": gate(candidate, dual, 12),
            "rejection_remains": gate(candidate, rejected, 12),
            "hard_fail_blocks": gate(candidate, valid, 12, hard_evidence_passes=False)}


def self_test(report):
    assert report["current"]["disposition"] == "APPROVED_CONTRACT"
    for name in ("revised_asset", "changed_destination", "expired", "single_signer"):
        assert report[name]["disposition"] == "WAIT_FOR_APPROVAL"
    for name in ("rejection_remains", "hard_fail_blocks"):
        assert report[name]["disposition"] == "BLOCK"
    assert report["policy_trigger"]["low_confidence"] == "REQUEST_REVIEW"
    assert report["policy_trigger"]["detected_hard_fail"] == "STOP_FOR_REPAIR"
    assert all(not case["release_executed"] for case in report.values() if "release_executed" in case)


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
