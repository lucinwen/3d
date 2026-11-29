"""Exercise a synthetic read/write tool contract using only the standard library."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import NamedTuple


ID = re.compile(r"[a-z][a-z0-9-]{1,31}")
REVISION = re.compile(r"v[1-9][0-9]{0,5}")


def is_id(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def is_revision(value):
    return isinstance(value, str) and REVISION.fullmatch(value) is not None


def is_resolution(value):
    return type(value) is int and value in (512, 1024, 2048)


def is_count(value):
    return type(value) is int and value >= 0


class Tool(NamedTuple):
    inputs: dict
    outputs: dict
    writes: bool


ASSET_FIELDS = {"asset_id": is_id, "revision": is_revision}
TOOLS = {
    "inspect_asset": Tool(ASSET_FIELDS, ASSET_FIELDS | {"triangle_count": is_count}, False),
    "enqueue_preview": Tool(
        ASSET_FIELDS | {"resolution_px": is_resolution},
        ASSET_FIELDS | {"job_id": is_id, "resolution_px": is_resolution},
        True,
    ),
}


@dataclass(frozen=True)
class Context:
    """Trusted simulation data normally supplied from the host session."""

    project: str
    actor: str
    allowed_tools: frozenset[str]
    operation_id: str | None = None


class Rejected(Exception):
    """A safe and stable error code for a bad tool proposal."""


def reject_duplicate_keys(pairs):
    obj = {}
    for name, value in pairs:
        if name in obj:
            raise ValueError("duplicate key")
        obj[name] = value
    return obj


def reject_constant(value):
    raise ValueError("nonstandard JSON token")


def matches(value, fields):
    return (
        isinstance(value, dict)
        and value.keys() == fields.keys()
        and all(check(value[field]) for field, check in fields.items())
    )


def parse_arguments(raw, contract):
    if not isinstance(raw, str) or len(raw) > 4096:
        raise Rejected("INVALID_ARGUMENT_JSON")
    try:
        args = json.loads(
            raw,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_constant,
        )
    except (ValueError, RecursionError) as error:
        raise Rejected("INVALID_ARGUMENT_JSON") from error
    if not matches(args, contract):
        raise Rejected("INVALID_ARGUMENT_SCHEMA")
    return args


def result(call_id, status, code, data=None):
    return {"call_id": call_id, "status": status, "code": code, "data": data}


def checked_output(call_id, args, tool, output, success_code):
    # Shared fields bind the output to the particular requested input.
    if matches(output, tool.outputs) and all(output[key] == value for key, value in args.items()):
        return result(call_id, "ok", success_code, output)
    return result(call_id, "unknown" if tool.writes else "failed", "INVALID_TOOL_OUTPUT")


class Backend:
    """Single-process fixture with a synthetic authoritative committed-job ledger."""

    def __init__(self):
        self.assets = {
            ("studio-a", "robot-mesh"): ("v7", 12400),
            ("studio-b", "tree-mesh"): ("v2", 1900),
        }
        self.jobs = {}

    def invoke(self, context, call_id, name, raw, simulated_fault=None):
        # The outer protocol is already adapted to a correlatable tool-call record.
        tool = TOOLS.get(name)
        if tool is None:
            return result(call_id, "rejected", "UNKNOWN_TOOL")
        try:
            args = parse_arguments(raw, tool.inputs)
        except Rejected as error:
            return result(call_id, "rejected", str(error))
        if name not in context.allowed_tools:
            return result(call_id, "rejected", "TOOL_DENIED")
        asset = self.assets.get((context.project, args["asset_id"]))
        if asset is None:
            return result(call_id, "rejected", "ASSET_UNAVAILABLE_IN_SCOPE")

        current_revision, triangles = asset
        if not tool.writes:
            if current_revision != args["revision"]:
                return result(call_id, "rejected", "REVISION_MISMATCH")
            output = args | {"triangle_count": triangles}
            if simulated_fault == "invalid_read":
                output["triangle_count"] = -1
            return checked_output(call_id, args, tool, output, "ASSET_INSPECTED")

        if not context.operation_id:
            return result(call_id, "rejected", "MISSING_OPERATION_ID")
        key = (context.project, context.actor, name, context.operation_id)
        committed = self.jobs.get(key)
        if committed is not None:
            recorded_args, output = committed
            if recorded_args != args:
                return result(call_id, "rejected", "OPERATION_CONFLICT")
            return checked_output(call_id, args, tool, output.copy(), "EXISTING_JOB")

        if current_revision != args["revision"]:
            return result(call_id, "rejected", "REVISION_MISMATCH")
        if simulated_fault == "before_commit":
            return result(call_id, "retryable", "NO_COMMIT_TRANSIENT")
        output = args | {"job_id": f"job-{len(self.jobs) + 1:03d}"}
        self.jobs[key] = (args.copy(), output.copy())
        if simulated_fault == "after_commit":
            return result(call_id, "unknown", "ACKNOWLEDGMENT_LOST")
        if simulated_fault == "invalid_write":
            output["asset_id"] = "wrong-asset"
        return checked_output(call_id, args, tool, output, "JOB_ENQUEUED")

    def lookup_operation(self, context, call_id, operation_args):
        """Read an already-validated frozen intent from the host, without invoking a write."""
        name = "enqueue_preview"
        asset_key = (context.project, operation_args["asset_id"])
        if name not in context.allowed_tools or asset_key not in self.assets:
            return result(call_id, "rejected", "OPERATION_LOOKUP_DENIED")
        key = (context.project, context.actor, name, context.operation_id)
        committed = self.jobs.get(key)
        if committed is None:
            return result(call_id, "unknown", "NO_COMMIT_EVIDENCE")
        recorded_args, output = committed
        if recorded_args != operation_args:
            return result(call_id, "rejected", "OPERATION_CONFLICT")
        return checked_output(call_id, operation_args, TOOLS[name], output.copy(), "JOB_RECONCILED")


def run_fixtures():
    backend = Backend()
    allowed = frozenset(TOOLS)
    read_only = Context("studio-a", "artist-a", frozenset({"inspect_asset"}))
    preview_a = Context("studio-a", "artist-a", allowed, "intent-a")
    preview_b = Context("studio-a", "artist-a", allowed, "intent-b")
    preview_c = Context("studio-a", "artist-a", allowed, "intent-c")
    preview_d = Context("studio-a", "artist-a", allowed, "intent-d")
    read_args = {"asset_id": "robot-mesh", "revision": "v7"}
    write_args = read_args | {"resolution_px": 1024}
    rows = []

    def invoke(label, context, tool, args, fault=None):
        raw = args if isinstance(args, str) else json.dumps(args)
        observation = backend.invoke(context, label, tool, raw, fault)
        rows.append({"case": label, "result": observation, "committed_jobs": len(backend.jobs)})

    def lookup(label, context):
        observation = backend.lookup_operation(context, label, write_args)
        rows.append({"case": label, "result": observation, "committed_jobs": len(backend.jobs)})

    invoke("valid-read", read_only, "inspect_asset", read_args)
    invoke("unknown-tool", read_only, "create_scene", read_args)
    invoke("malformed-args", read_only, "inspect_asset", '{"asset_id":')
    invoke("duplicate-args", read_only, "inspect_asset",
           '{"asset_id":"robot-mesh","asset_id":"tree-mesh","revision":"v7"}')
    invoke("non-finite-args", read_only, "inspect_asset", '{"asset_id":NaN,"revision":"v7"}')
    invoke("extra-field", read_only, "inspect_asset", read_args | {"project": "studio-b"})
    invoke("denied-write", read_only, "enqueue_preview", write_args)
    invoke("outside-scope", preview_a, "inspect_asset",
           {"asset_id": "tree-mesh", "revision": "v2"})
    invoke("stale-revision", preview_a, "enqueue_preview", write_args | {"revision": "v6"})
    invoke("invalid-resolution", preview_a, "enqueue_preview", write_args | {"resolution_px": True})
    invoke("invalid-read", read_only, "inspect_asset", read_args, "invalid_read")
    invoke("missing-operation", Context("studio-a", "artist-a", allowed), "enqueue_preview", write_args)
    invoke("before-commit", preview_a, "enqueue_preview", write_args, "before_commit")
    invoke("retry-commit", preview_a, "enqueue_preview", write_args)
    invoke("same-operation", preview_a, "enqueue_preview", write_args)
    invoke("operation-conflict", preview_a, "enqueue_preview", write_args | {"resolution_px": 2048})
    invoke("lost-ack", preview_b, "enqueue_preview", write_args, "after_commit")
    lookup("reconcile-ack", preview_b)
    invoke("invalid-write", preview_c, "enqueue_preview", write_args, "invalid_write")
    lookup("reconcile-output", preview_c)
    lookup("absent-ledger", preview_d)
    return {"schema_version": "tool-contract-lab/1", "cases": rows}


EXPECTED = {
    "valid-read": ("ok", "ASSET_INSPECTED", 0),
    "unknown-tool": ("rejected", "UNKNOWN_TOOL", 0),
    "malformed-args": ("rejected", "INVALID_ARGUMENT_JSON", 0),
    "duplicate-args": ("rejected", "INVALID_ARGUMENT_JSON", 0),
    "non-finite-args": ("rejected", "INVALID_ARGUMENT_JSON", 0),
    "extra-field": ("rejected", "INVALID_ARGUMENT_SCHEMA", 0),
    "denied-write": ("rejected", "TOOL_DENIED", 0),
    "outside-scope": ("rejected", "ASSET_UNAVAILABLE_IN_SCOPE", 0),
    "stale-revision": ("rejected", "REVISION_MISMATCH", 0),
    "invalid-resolution": ("rejected", "INVALID_ARGUMENT_SCHEMA", 0),
    "invalid-read": ("failed", "INVALID_TOOL_OUTPUT", 0),
    "missing-operation": ("rejected", "MISSING_OPERATION_ID", 0),
    "before-commit": ("retryable", "NO_COMMIT_TRANSIENT", 0),
    "retry-commit": ("ok", "JOB_ENQUEUED", 1),
    "same-operation": ("ok", "EXISTING_JOB", 1),
    "operation-conflict": ("rejected", "OPERATION_CONFLICT", 1),
    "lost-ack": ("unknown", "ACKNOWLEDGMENT_LOST", 2),
    "reconcile-ack": ("ok", "JOB_RECONCILED", 2),
    "invalid-write": ("unknown", "INVALID_TOOL_OUTPUT", 3),
    "reconcile-output": ("ok", "JOB_RECONCILED", 3),
    "absent-ledger": ("unknown", "NO_COMMIT_EVIDENCE", 3),
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def self_test(report):
    require(len(report["cases"]) == len(EXPECTED), "unexpected case count")
    actual = {}
    observed_jobs = {}
    for row in report["cases"]:
        name = row["case"]
        response = row["result"]
        require(response["call_id"] == name, f"incorrect call correlation: {name}")
        actual[name] = (response["status"], response["code"], row["committed_jobs"])
        if response["status"] != "ok":
            require(response["data"] is None, f"unexpected error data: {name}")
        elif "job_id" in response["data"]:
            observed_jobs[name] = response["data"]["job_id"]
    require(actual == EXPECTED, "status, reason code or committed job count differs")
    require(observed_jobs == {
        "retry-commit": "job-001",
        "same-operation": "job-001",
        "reconcile-ack": "job-002",
        "reconcile-output": "job-003",
    }, "replay or reconciliation returned a different job")
    require(report == run_fixtures(), "exercise result is not deterministic")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    report = run_fixtures()
    if args.self_test:
        self_test(report)
        report["self_test_passed"] = True
    body = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_bytes(body.encode("utf-8"))
        print(f"{len(report['cases'])} synthetic cases")
    else:
        print(body, end="")


if __name__ == "__main__":
    main()
