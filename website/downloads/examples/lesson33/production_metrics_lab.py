"""Compute production metrics from a tiny, auditable synthetic job cohort."""

import argparse
from collections import Counter
from dataclasses import dataclass
import json
from math import ceil
from pathlib import Path


@dataclass(frozen=True)
class Attempt:
    ended_ms: int
    outcome: str
    cost_cents: int
    rework_ms: int = 0


@dataclass(frozen=True)
class Job:
    job_id: str
    admitted_ms: int
    deadline_ms: int
    terminal: bool
    attempts: tuple[Attempt, ...]


JOBS = (
    Job("A", 0, 100, True, (Attempt(40, "accepted", 120),)),
    Job("B", 0, 100, True, (Attempt(40, "qa_failed", 80), Attempt(90, "accepted", 100, 30))),
    Job("C", 0, 100, True, (Attempt(30, "transient_tool", 60), Attempt(155, "accepted", 150, 25))),
    Job("D", 20, 120, True, (Attempt(50, "input_contract", 40),)),
    Job("E", 80, 180, False, (Attempt(130, "transient_tool", 70),)),
    Job("F", 0, 100, False, (Attempt(80, "qa_failed", 50),)),
)
AS_OF_MS = 160


def validate(jobs, as_of_ms):
    ids = set()
    allowed = {"accepted", "qa_failed", "transient_tool", "input_contract"}
    for job in jobs:
        if job.job_id in ids or not 0 <= job.admitted_ms < job.deadline_ms:
            raise ValueError(f"invalid identity or deadline: {job.job_id}")
        ids.add(job.job_id)
        if job.admitted_ms > as_of_ms or (job.terminal and not job.attempts):
            raise ValueError(f"invalid snapshot state: {job.job_id}")
        previous = job.admitted_ms
        for index, attempt in enumerate(job.attempts):
            if not previous <= attempt.ended_ms <= as_of_ms:
                raise ValueError(f"non-monotonic or future event: {job.job_id}")
            if attempt.cost_cents < 0 or attempt.rework_ms < 0 or attempt.outcome not in allowed:
                raise ValueError(f"invalid attempt: {job.job_id}")
            if attempt.outcome == "accepted" and (index != len(job.attempts) - 1 or not job.terminal):
                raise ValueError(f"accepted job cannot have later attempts or remain open: {job.job_id}")
            previous = attempt.ended_ms


def ratio(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "value": numerator / denominator if denominator else None}


def latency(values):
    ordered = sorted(values)
    if not ordered:
        return {"n": 0, "p50_ms": None, "p95_ms": None}
    return {"n": len(ordered), "p50_ms": ordered[ceil(.5 * len(ordered)) - 1],
            "p95_ms": ordered[ceil(.95 * len(ordered)) - 1]}


def summarize(jobs, as_of_ms):
    validate(jobs, as_of_ms)
    delivered = [job for job in jobs if job.terminal and job.attempts[-1].outcome == "accepted"]
    failed = [job for job in jobs if job.terminal and job.attempts[-1].outcome != "accepted"]
    eligible_deadline = [job for job in jobs if job.deadline_ms <= as_of_ms]
    on_time = sum(job in delivered and job.attempts[-1].ended_ms <= job.deadline_ms for job in eligible_deadline)
    initial_reviews = [job for job in jobs if job.attempts]
    spent = sum(attempt.cost_cents for job in jobs for attempt in job.attempts)
    terminal_spent = sum(attempt.cost_cents for job in delivered + failed for attempt in job.attempts)
    reason_counts = Counter(attempt.outcome for job in jobs for attempt in job.attempts if attempt.outcome != "accepted")
    terminal_reasons = Counter(job.attempts[-1].outcome for job in failed)
    return {
        "protocol": "eligible_admitted_cohort_v1",
        "as_of_ms": as_of_ms,
        "jobs": len(jobs), "delivered": len(delivered), "terminal_failed": len(failed),
        "pending": sum(not job.terminal for job in jobs),
        "pending_before_deadline": sum(not job.terminal and job.deadline_ms > as_of_ms for job in jobs),
        "pending_past_deadline": sum(not job.terminal and job.deadline_ms <= as_of_ms for job in jobs),
        "deadline_delivery": ratio(on_time, len(eligible_deadline)),
        "eventual_delivery_so_far": ratio(len(delivered), len(jobs)),
        "first_attempt_pass_observed": ratio(sum(job.attempts[0].outcome == "accepted" for job in initial_reviews),
                                            len(initial_reviews)),
        "delivery_latency": latency([job.attempts[-1].ended_ms - job.admitted_ms for job in delivered]),
        "terminal_failure_latency": latency([job.attempts[-1].ended_ms - job.admitted_ms for job in failed]),
        "rework_ms_all_observed_attempts": sum(attempt.rework_ms for job in jobs for attempt in job.attempts),
        "observed_spend_cents": spent,
        "terminal_spend_cents": terminal_spent,
        "terminal_spend_per_delivered_cents": ratio(terminal_spent, len(delivered)),
        "attempt_failure_reasons": dict(sorted(reason_counts.items())),
        "terminal_failure_reasons": dict(sorted(terminal_reasons.items())),
        "limits": "Synthetic events and cost units only. No real telemetry, queue model or production SLO validation.",
    }


def self_test(report):
    assert report["jobs"] == 6 and report["delivered"] == 3
    assert report["terminal_failed"] == 1 and report["pending"] == 2
    assert report["pending_before_deadline"] == report["pending_past_deadline"] == 1
    assert report["deadline_delivery"] == ratio(2, 5)
    assert report["first_attempt_pass_observed"] == ratio(1, 6)
    assert report["delivery_latency"] == {"n": 3, "p50_ms": 90, "p95_ms": 155}
    assert report["terminal_failure_latency"]["p95_ms"] == 30
    assert report["observed_spend_cents"] == 670 and report["terminal_spend_cents"] == 550
    assert report["rework_ms_all_observed_attempts"] == 55
    assert report["attempt_failure_reasons"]["transient_tool"] == 2
    assert report["terminal_failure_reasons"] == {"input_contract": 1}
    assert summarize((), AS_OF_MS)["deadline_delivery"]["value"] is None
    for bad in (JOBS + JOBS[:1], (Job("X", 0, 100, True, (Attempt(161, "accepted", 1),)),)):
        try:
            summarize(bad, AS_OF_MS)
        except ValueError:
            continue
        raise AssertionError("invalid cohort was accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = summarize(JOBS, AS_OF_MS)
    if args.self_test:
        self_test(report)
    output = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8", newline="\n")
    print(output, end="")


if __name__ == "__main__":
    main()
