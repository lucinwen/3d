"""Replay synthetic tool timeouts, bounded retries and conditional compensation."""

import argparse
import hashlib
import json
from pathlib import Path


class TimedOut(Exception):
    pass


class PermanentFailure(Exception):
    pass


class ToolLedger:
    def __init__(self):
        self.receipts = {}
        self.applied = 0
        self.compensated = set()

    def invoke(self, key, candidate, scenario):
        if key in self.receipts:
            if self.receipts[key]["candidate"] != candidate:
                raise PermanentFailure("same operation key with different input")
            return self.receipts[key]
        if scenario == "bad_input":
            raise PermanentFailure("unsupported asset")
        if scenario == "timeout_before_effect":
            raise TimedOut("no receipt from caller side")
        self.applied += 1
        self.receipts[key] = {"candidate": candidate, "receipt": f"R{self.applied}"}
        if scenario == "timeout_after_effect":
            raise TimedOut("no receipt from caller side")
        return self.receipts[key]

    def lookup(self, key, *, status_available):
        if not status_available:
            return "UNKNOWN", None
        if key in self.receipts:
            return "FOUND", self.receipts[key]
        return "AUTHORITATIVELY_ABSENT", None

    def compensate(self, key, expected_receipt):
        if self.receipts.get(key, {}).get("receipt") != expected_receipt:
            return "CONFLICT"
        if expected_receipt in self.compensated:
            return "ALREADY_COMPENSATED"
        self.compensated.add(expected_receipt)
        return "COMPENSATION_RECORDED"


def stable_operation(job, revision):
    payload = json.dumps([job, "register_candidate", revision], separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def run(job, revision, ledger, scenarios, *, status_available=True, max_attempts=3):
    if not scenarios or max_attempts < 1 or max_attempts > 6:
        raise ValueError("bounded synthetic policy requires 1–6 attempts")
    key = stable_operation(job, revision)
    events = []
    for attempt in range(1, max_attempts + 1):
        event = {"attempt": attempt}
        events.append(event)
        try:
            receipt = ledger.invoke(key, revision, scenarios[min(attempt - 1, len(scenarios) - 1)])
        except TimedOut:
            status, receipt = ledger.lookup(key, status_available=status_available)
            event.update(outcome="TIMEOUT", reconciliation=status)
            if status == "UNKNOWN":
                return {"terminal": "NEEDS_HUMAN", "key": key, "events": events, "receipt": None}
            if status == "FOUND":
                return {"terminal": "DONE_RECONCILED", "key": key, "events": events, "receipt": receipt}
            if attempt < max_attempts:
                event["next_backoff_ms"] = min(100 * 2 ** (attempt - 1), 400)
        except PermanentFailure as failure:
            event.update(outcome="PERMANENT", cause=str(failure))
            return {"terminal": "FAILED", "key": key, "events": events, "receipt": None}
        else:
            event["outcome"] = "DONE"
            return {"terminal": "DONE", "key": key, "events": events, "receipt": receipt}
    return {"terminal": "BUDGET_EXHAUSTED", "key": key, "events": events, "receipt": None}


def demo():
    recovered_ledger, late_ledger, uncertain_ledger = ToolLedger(), ToolLedger(), ToolLedger()
    recovered = run("A", "mesh-v1", recovered_ledger, ["timeout_before_effect", "success"])
    late = run("B", "mesh-v1", late_ledger, ["timeout_after_effect"])
    replay = run("B", "mesh-v1", late_ledger, ["success"])
    uncertain = run("C", "mesh-v1", uncertain_ledger, ["timeout_after_effect"], status_available=False)
    exhausted = run("D", "mesh-v1", ToolLedger(), ["timeout_before_effect"])
    bad = run("E", "mesh-v1", ToolLedger(), ["bad_input"])
    comp = late_ledger.compensate(late["key"], late["receipt"]["receipt"])
    return {"before_commit_timeout": recovered, "after_commit_timeout": late, "replay": replay,
            "unknown_receipt": uncertain, "exhausted": exhausted, "permanent": bad,
            "effects": {"before": recovered_ledger.applied, "after_and_replay": late_ledger.applied,
                        "unknown": uncertain_ledger.applied},
            "compensation": [comp, late_ledger.compensate(late["key"], late["receipt"]["receipt"]),
                             late_ledger.compensate(late["key"], "R-other")],
            "limits": "In-memory fixture with authoritative lookup when enabled; no network, actual delay or durable storage."}


def self_test(report):
    assert report["before_commit_timeout"]["terminal"] == "DONE"
    assert report["before_commit_timeout"]["events"][0]["next_backoff_ms"] == 100
    assert report["after_commit_timeout"]["terminal"] == "DONE_RECONCILED"
    assert report["replay"]["receipt"] == report["after_commit_timeout"]["receipt"]
    assert report["effects"] == {"before": 1, "after_and_replay": 1, "unknown": 1}
    assert report["unknown_receipt"]["terminal"] == "NEEDS_HUMAN"
    assert len(report["unknown_receipt"]["events"]) == 1
    assert report["exhausted"]["terminal"] == "BUDGET_EXHAUSTED" and len(report["exhausted"]["events"]) == 3
    assert report["permanent"]["terminal"] == "FAILED" and len(report["permanent"]["events"]) == 1
    assert report["compensation"] == ["COMPENSATION_RECORDED", "ALREADY_COMPENSATED", "CONFLICT"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = demo()
    if args.self_test:
        self_test(report)
    text = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")


if __name__ == "__main__":
    main()
