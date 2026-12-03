"""Exercise durable transitions for synthetic 3D asset metadata in SQLite."""
import argparse
from collections.abc import Callable
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile


DATABASE_SCHEMA = """
CREATE TABLE checkpoints (
    task_id TEXT PRIMARY KEY,
    row_version INTEGER NOT NULL CHECK (row_version >= 0),
    schema_version INTEGER NOT NULL,
    phase TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE receipts (
    task_id TEXT NOT NULL REFERENCES checkpoints(task_id),
    operation_id TEXT NOT NULL,
    request TEXT NOT NULL,
    result TEXT NOT NULL,
    PRIMARY KEY (task_id, operation_id)
);
"""
TRANSITIONS = {
    ("RECEIVED", "START"): "RUNNING",
    ("RUNNING", "OUTPUT_RECORDED"): "VALIDATING",
    ("VALIDATING", "QA_PASSED"): "DELIVERED",
    ("VALIDATING", "QA_REJECTED"): "NEEDS_REVIEW",
}
CURRENT_SCHEMA = 2


class Rejected(Exception):
    """A logical request that can be reported without changing state."""


class InjectedFailure(Exception):
    """Test-only interruption after an UPDATE and before its receipt."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fixture_ref(label):
    digest = hashlib.sha256(label.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def is_digest_ref(value):
    return (
        isinstance(value, str)
        and value.startswith("sha256:")
        and len(value) == 71
        and all(character in "0123456789abcdef" for character in value[7:])
    )


@contextmanager
def open_database(path):
    connection = sqlite3.connect(path, isolation_level=None)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
    finally:
        connection.close()


def read_checkpoint(connection, task_id):
    row = connection.execute(
        "SELECT * FROM checkpoints WHERE task_id = ?", (task_id,)
    ).fetchone()
    if row is None:
        raise Rejected("unknown_task")
    return {
        "task_id": row["task_id"],
        "row_version": row["row_version"],
        "schema_version": row["schema_version"],
        "phase": row["phase"],
        "data": json.loads(row["data"]),
    }


def next_checkpoint(current, event, payload):
    next_state = {
        **current,
        "row_version": current["row_version"] + 1,
        "data": current["data"].copy(),
    }
    data = next_state["data"]
    schema = current["schema_version"]
    phase = current["phase"]
    if event == "UPGRADE":
        if schema != 1 or phase != "RECEIVED" or payload:
            raise Rejected("unsupported_upgrade")
        if not is_digest_ref(data.get("asset")) or "input_ref" in data:
            raise Rejected("malformed_legacy_data")
        data["input_ref"] = data.pop("asset")
        next_state["schema_version"] = CURRENT_SCHEMA
        return next_state

    if schema != CURRENT_SCHEMA:
        raise Rejected("unsupported_schema")
    if (phase, event) not in TRANSITIONS:
        raise Rejected("invalid_transition")
    next_state["phase"] = TRANSITIONS[phase, event]

    if event == "START" and payload:
        raise Rejected("unexpected_payload")
    if event == "OUTPUT_RECORDED":
        output_ref = payload.get("output_ref")
        if set(payload) != {"output_ref"} or not is_digest_ref(output_ref):
            raise Rejected("invalid_output_ref")
        data["output_ref"] = output_ref
    if event in {"QA_PASSED", "QA_REJECTED"}:
        if set(payload) != {"output_ref", "qa_ref"} or not is_digest_ref(payload["qa_ref"]):
            raise Rejected("invalid_qa_evidence")
        if payload["output_ref"] != data["output_ref"]:
            raise Rejected("qa_output_mismatch")
        data["qa_ref"] = payload["qa_ref"]
    return next_state


def apply(connection, task_id, operation_id, expected_version, event, payload, *, interrupt=False):
    request = canonical({"event": event, "payload": payload})
    # The payload fingerprint excludes the CAS version. A retry retains its identity.
    connection.execute("BEGIN IMMEDIATE")
    with connection:
        existing = connection.execute(
            "SELECT request, result FROM receipts WHERE task_id = ? AND operation_id = ?",
            (task_id, operation_id),
        ).fetchone()
        if existing is not None:
            if request != existing["request"]:
                raise Rejected("operation_payload_mismatch")
            return {"status": "replayed", "receipt": json.loads(existing["result"])}

        current = read_checkpoint(connection, task_id)
        if expected_version != current["row_version"]:
            raise Rejected("version_conflict")
        updated = next_checkpoint(current, event, payload)
        result = connection.execute(
            """
            UPDATE checkpoints
            SET row_version = ?, schema_version = ?, phase = ?, data = ?
            WHERE task_id = ? AND row_version = ?
            """,
            (
                updated["row_version"], updated["schema_version"], updated["phase"],
                canonical(updated["data"]), task_id, expected_version,
            ),
        )
        if result.rowcount != 1:
            raise Rejected("version_conflict")
        if interrupt:
            raise InjectedFailure("after_update_before_receipt")

        receipt = {"event": event, "from_phase": current["phase"], "checkpoint": updated}
        connection.execute(
            "INSERT INTO receipts VALUES (?, ?, ?, ?)",
            (task_id, operation_id, request, canonical(receipt)),
        )
        return {"status": "applied", "receipt": receipt}


def record_outcome(action: Callable[[], dict]):
    try:
        return action()
    except (Rejected, InjectedFailure) as error:
        return {"status": "interrupted" if isinstance(error, InjectedFailure) else "rejected",
                "reason": str(error)}


def seed_database(connection):
    connection.executescript(DATABASE_SCHEMA)
    connection.executemany(
        "INSERT INTO checkpoints VALUES (?, 0, ?, 'RECEIVED', ?)",
        (
            ("lantern", 1, canonical({"asset": fixture_ref("lantern-input")})),
            ("chair", 2, canonical({"input_ref": fixture_ref("chair-input")})),
            ("future", 99, canonical({"input_ref": fixture_ref("future-input")})),
        ),
    )


def run_scenario(database_path):
    trace = {}
    output_ref = fixture_ref("lantern-output")
    qa_payload = {"output_ref": output_ref, "qa_ref": fixture_ref("lantern-qa")}
    with open_database(database_path) as first, open_database(database_path) as second:
        seed_database(first)
        trace["legacy_checkpoint"] = read_checkpoint(first, "lantern")
        trace["migration"] = apply(first, "lantern", "migrate", 0, "UPGRADE", {})
        trace["unsupported_schema"] = record_outcome(
            lambda: apply(first, "future", "start", 0, "START", {})
        )
        trace["invalid_transition"] = record_outcome(
            lambda: apply(first, "lantern", "qa-too-early", 1, "QA_PASSED", qa_payload)
        )
        worker_a = read_checkpoint(first, "lantern")
        worker_b = read_checkpoint(second, "lantern")
        trace["worker_versions_before"] = [worker_a["row_version"], worker_b["row_version"]]
        trace["start"] = apply(first, "lantern", "start", worker_a["row_version"], "START", {})
        trace["stale_writer"] = record_outcome(
            lambda: apply(second, "lantern", "stale-start", worker_b["row_version"], "START", {})
        )
        trace["interrupted_write"] = record_outcome(
            lambda: apply(first, "lantern", "output", 2, "OUTPUT_RECORDED",
                          {"output_ref": output_ref}, interrupt=True)
        )

    with open_database(database_path) as resumed:
        trace["checkpoint_after_reopen"] = read_checkpoint(resumed, "lantern")
        trace["output_retry"] = apply(
            resumed, "lantern", "output", 2, "OUTPUT_RECORDED", {"output_ref": output_ref}
        )
        trace["wrong_asset_qa"] = record_outcome(
            lambda: apply(resumed, "lantern", "wrong-asset", 3, "QA_PASSED",
                          {"output_ref": fixture_ref("other-output"), "qa_ref": qa_payload["qa_ref"]})
        )
        trace["delivery"] = apply(resumed, "lantern", "qa", 3, "QA_PASSED", qa_payload)
        trace["replayed_start"] = apply(resumed, "lantern", "start", 1, "START", {})
        trace["different_payload_same_key"] = record_outcome(
            lambda: apply(resumed, "lantern", "output", 4, "OUTPUT_RECORDED",
                          {"output_ref": fixture_ref("different-lantern-output")})
        )
        trace["terminal_guard"] = record_outcome(
            lambda: apply(resumed, "lantern", "restart", 4, "START", {})
        )

        chair_output = fixture_ref("chair-output")
        apply(resumed, "chair", "start", 0, "START", {})
        apply(resumed, "chair", "output", 1, "OUTPUT_RECORDED", {"output_ref": chair_output})
        trace["review_route"] = apply(
            resumed, "chair", "qa", 2, "QA_REJECTED",
            {"output_ref": chair_output, "qa_ref": fixture_ref("chair-qa")}
        )
        trace["final_checkpoint"] = read_checkpoint(resumed, "lantern")
        trace["future_checkpoint"] = read_checkpoint(resumed, "future")
        trace["receipt_count_by_task"] = dict(resumed.execute(
            "SELECT task_id, COUNT(*) FROM receipts GROUP BY task_id"
        ).fetchall())
    return trace


def self_test(trace):
    legacy = trace["legacy_checkpoint"]
    migrated = trace["migration"]["receipt"]["checkpoint"]
    started = trace["start"]["receipt"]["checkpoint"]
    delivered = trace["delivery"]["receipt"]["checkpoint"]
    checks = {
        "migration_preserves_input_and_advances_version":
            migrated["schema_version"] == 2 and migrated["row_version"] == 1
            and migrated["phase"] == legacy["phase"]
            and migrated["data"] == {"input_ref": legacy["data"]["asset"]},
        "unknown_schema_stays_unchanged":
            trace["unsupported_schema"]["reason"] == "unsupported_schema"
            and trace["future_checkpoint"]["row_version"] == 0,
        "premature_qa_is_rejected": trace["invalid_transition"]["reason"] == "invalid_transition",
        "stale_writer_is_rejected":
            trace["worker_versions_before"] == [1, 1]
            and trace["stale_writer"]["reason"] == "version_conflict",
        "interrupted_update_rolls_back":
            trace["interrupted_write"] == {
                "status": "interrupted", "reason": "after_update_before_receipt"
            }
            and trace["checkpoint_after_reopen"] == started,
        "fresh_connection_applies_previously_uncommitted_key":
            trace["output_retry"]["status"] == "applied"
            and trace["output_retry"]["receipt"]["checkpoint"]["row_version"] == 3,
        "qa_for_another_output_is_rejected": trace["wrong_asset_qa"]["reason"] == "qa_output_mismatch",
        "valid_evidence_delivers_exactly_one_version":
            delivered["phase"] == "DELIVERED" and delivered["row_version"] == 4
            and delivered["data"]["qa_ref"] == fixture_ref("lantern-qa"),
        "late_duplicate_returns_historical_receipt":
            trace["replayed_start"]["status"] == "replayed"
            and trace["replayed_start"]["receipt"] == trace["start"]["receipt"]
            and trace["final_checkpoint"] == delivered,
        "changed_payload_cannot_reuse_key":
            trace["different_payload_same_key"]["reason"] == "operation_payload_mismatch",
        "terminal_state_cannot_restart": trace["terminal_guard"]["reason"] == "invalid_transition",
        "quality_failure_routes_to_review_with_task_scoped_keys":
            trace["review_route"]["receipt"]["checkpoint"]["phase"] == "NEEDS_REVIEW"
            and trace["receipt_count_by_task"] == {"chair": 3, "lantern": 4},
    }
    failures = [name for name, passed in checks.items() if not passed]
    if failures:
        raise AssertionError(", ".join(failures))
    return list(checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true", help="check all fixture expectations")
    parser.add_argument("--output", type=Path, help="write a UTF-8 JSON report")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="lesson46-") as work:
        trace = run_scenario(Path(work) / "checkpoints.sqlite3")
    checks = self_test(trace) if args.self_test else []
    report = {
        "report_schema": "lesson46-state-lab/1",
        "fixture_kind": "synthetic asset metadata",
        "trace": trace,
        "self_test_checks": checks,
    }
    report_text = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(report_text, encoding="utf-8", newline="\n")
        if checks:
            print(f"{len(checks)} fixture checks passed")
    else:
        print(report_text, end="")


if __name__ == "__main__":
    main()
