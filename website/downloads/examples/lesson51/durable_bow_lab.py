"""Local lesson-51 capstone with native OBJ, saved approvals and a lost-ack restart."""

import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from workbench_lab import triangle_area_squared


HERE = Path(__file__).resolve().parent
CONTRACT = HERE / "capstone-contract.json"
SOURCE = HERE / "bow-offset.obj"
LOST_ACK = 75


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def read_json(file):
    return json.loads(file.read_bytes())


def write_json(file, document):
    file.write_text(json.dumps(document, indent=2, sort_keys=True, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def parse_obj(content):
    """Only the position/index triangle subset used by the included fixture."""
    vertices, faces = [], []
    for line in content.decode("ascii").splitlines():
        fields = line.split("#", 1)[0].split()
        if not fields or fields[0] == "o":
            continue
        record, *values = fields
        if record == "v" and len(values) == 3:
            point = tuple(map(float, values))
            if all(math.isfinite(x) for x in point):
                vertices.append(point)
                continue
        if record == "f" and len(values) == 3:
            face = tuple(int(index) - 1 for index in values)
            if all(0 <= index < len(vertices) for index in face):
                faces.append(face)
                continue
        raise ValueError(f"Unsupported or invalid fixture OBJ record: {line}")
    return vertices, faces


def translated_obj(source, translation):
    vertices, faces = parse_obj(source)
    lines = ["# Lesson 51 repaired synthetic bow blank", "o bow_local_candidate"]
    for point in vertices:
        values = tuple(origin + delta for origin, delta in zip(point, translation))
        lines.append("v " + " ".join(f"{value:.6f}" for value in values))
    lines.extend("f " + " ".join(str(index + 1) for index in face) for face in faces)
    return ("\n".join(lines) + "\n").encode("ascii")


def measure(content, contract_bytes):
    vertices, faces = parse_obj(content)
    contract = json.loads(contract_bytes)
    points = {}
    for name, landmark in sorted(contract["landmarks"].items()):
        samples = [vertices[index - 1] for index in landmark["indices_one_based"]]
        center = [round(sum(column) / len(samples), 6) for column in zip(*samples)]
        points[name] = {"position_m": center,
                        "error_m": round(math.dist(center, landmark["reference_m"]), 6)}
    span = round(math.dist(points["upper_tip"]["position_m"], points["lower_tip"]["position_m"]), 6)
    edges = Counter((face[i], face[(i + 1) % 3]) for face in faces for i in range(3))
    topology_ok = (bool(edges) and all(count == 1 and edges.get((b, a)) == 1
                                     for (a, b), count in edges.items())
                   and all(triangle_area_squared(*(vertices[i] for i in face)) > 1e-12 for face in faces))
    rules = {
        "grip": points["grip"]["error_m"] <= contract["grip_tolerance_m"],
        "tip_positions": all(points[name]["error_m"] <= contract["grip_tolerance_m"]
                             for name in ("lower_tip", "upper_tip")),
        "span": abs(span - contract["expected_span_m"]) <= contract["span_tolerance_m"],
        "closed_oriented_fixture": topology_ok,
    }
    return {"artifact_sha256": sha256(content), "contract_sha256": sha256(contract_bytes),
            "ruleset": contract["ruleset"], "units": contract["units"], "axes": contract["axes"],
            "vertices": len(vertices), "triangles": len(faces), "span_m": span, "landmarks": points,
            "rules": rules, "pass": all(rules.values())}


def persist_candidate(work, name, content, contract_bytes, scope):
    asset = work / (name + ".obj")
    asset.write_bytes(content)
    report_file = work / (name + "-qa.json")
    report = measure(content, contract_bytes)
    write_json(report_file, report)
    if report["pass"]:
        # Simulated reviewer event. A service would accept this from a verified human identity.
        write_json(work / (name + "-approval.json"), {
            "approved": True, "reviewer": "simulated-technical-artist", "scope": scope,
            "artifact_sha256": report["artifact_sha256"], "qa_sha256": sha256(report_file.read_bytes()),
            "contract_sha256": report["contract_sha256"],
        })
    return report


def prepare(work):
    source = SOURCE.read_bytes()
    contract_bytes = CONTRACT.read_bytes()
    contract = json.loads(contract_bytes)
    (work / "contract.json").write_bytes(contract_bytes)
    raw = persist_candidate(work, "raw", source, contract_bytes, contract["scope"])
    old_approval = {
        "approved": True, "reviewer": "simulated-technical-artist", "scope": contract["scope"],
        "artifact_sha256": raw["artifact_sha256"], "qa_sha256": sha256((work / "raw-qa.json").read_bytes()),
        "contract_sha256": raw["contract_sha256"],
    }
    write_json(work / "prior-approval.json", old_approval)
    translated = translated_obj(source, contract["allowed_repair_translation_m"])
    repaired = persist_candidate(work, "repaired", translated, contract_bytes, contract["scope"])
    if not repaired["pass"] or raw["pass"]:
        raise ValueError("Expected the original to fail and repaired fixture to pass")
    # Another fixture revision arrives with its own independent QA and approval, but reads epoch 0.
    competing = translated_obj(source, (-0.019, 0, 0))
    persist_candidate(work, "alternate", competing, contract_bytes, contract["scope"])
    with closing(sqlite3.connect(work / "release.sqlite3")) as db, db:
        db.execute("CREATE TABLE pointer (scope TEXT PRIMARY KEY, epoch INTEGER NOT NULL, artifact TEXT)")
        db.execute("CREATE TABLE receipts (op_key TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        db.execute("INSERT INTO pointer VALUES (?, ?, NULL)",
                   (contract["scope"], contract["expected_initial_epoch"]))


def publish(work, name, approval_name):
    contract_bytes = (work / "contract.json").read_bytes()
    contract = json.loads(contract_bytes)
    scope = contract["scope"]
    artifact = (work / (name + ".obj")).read_bytes()
    report_bytes = (work / (name + "-qa.json")).read_bytes()
    report = json.loads(report_bytes)
    approval_bytes = (work / approval_name).read_bytes()
    approval = json.loads(approval_bytes)
    binding = {"artifact_sha256": sha256(artifact), "qa_sha256": sha256(report_bytes),
               "contract_sha256": sha256(contract_bytes)}
    if not approval["approved"] or approval["scope"] != scope or any(
            approval[key] != value for key, value in binding.items()):
        return {"status": "APPROVAL_MISMATCH"}
    if not report["pass"] or measure(artifact, contract_bytes) != report:
        return {"status": "QA_MISMATCH"}
    expected = contract["expected_initial_epoch"]
    asset_sha = binding["artifact_sha256"]
    name_bytes = json.dumps([scope, expected, asset_sha, binding["qa_sha256"],
                             sha256(approval_bytes)], separators=(",", ":")).encode()
    op_key = sha256(name_bytes)
    with closing(sqlite3.connect(work / "release.sqlite3", isolation_level=None)) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            prior = db.execute("SELECT payload FROM receipts WHERE op_key = ?", (op_key,)).fetchone()
            if prior:
                return {"status": "REUSED_RECEIPT", "receipt": json.loads(prior[0])}
            moved = db.execute("UPDATE pointer SET epoch = epoch + 1, artifact = ? "
                               "WHERE scope = ? AND epoch = ?", (asset_sha, scope, expected))
            if moved.rowcount != 1:
                return {"status": "POINTER_CONFLICT"}
            receipt = {"op_key": op_key, "scope": scope, **binding,
                       "approval_sha256": sha256(approval_bytes),
                       "before_epoch": expected, "after_epoch": expected + 1}
            db.execute("INSERT INTO receipts VALUES (?, ?)", (op_key, json.dumps(receipt, sort_keys=True)))
            db.execute("COMMIT")
            return {"status": "COMMITTED", "receipt": receipt}
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")


def resume(work):
    replay = publish(work, "repaired", "repaired-approval.json")
    conflict = publish(work, "alternate", "alternate-approval.json")
    with closing(sqlite3.connect(work / "release.sqlite3")) as db:
        scope, epoch, artifact = db.execute("SELECT scope, epoch, artifact FROM pointer").fetchone()
        number = db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0]
    write_json(work / "recovered-receipt.json", replay)
    readback = {"scope": scope, "epoch": epoch, "artifact_sha256": artifact, "receipt_count": number}
    write_json(work / "release-readback.json", readback)
    if replay["status"] != "REUSED_RECEIPT" or conflict["status"] != "POINTER_CONFLICT":
        raise ValueError("Distinguish the original receipt from a different stale write")
    if number != 1 or epoch != replay["receipt"]["after_epoch"] or artifact != replay["receipt"]["artifact_sha256"]:
        raise ValueError("Release pointer, persisted artifact and single receipt disagree")
    return {"replay": replay, "alternate": conflict, "readback": readback}


def run_phase(phase, work):
    if phase == "prepare":
        prepare(work)
    elif phase == "commit-without-ack":
        stale = publish(work, "repaired", "prior-approval.json")
        write_json(work / "stale-approval-result.json", stale)
        result = publish(work, "repaired", "repaired-approval.json")
        if stale["status"] != "APPROVAL_MISMATCH" or result["status"] != "COMMITTED":
            raise ValueError("Expected wrong-version denial followed by the fresh commitment")
        # The transaction really committed. Exit without writing any client acknowledgement.
        os._exit(LOST_ACK)
    elif phase == "resume":
        write_json(work / "restart-result.json", resume(work))


def demo(work):
    for phase, expected_exit in (("prepare", 0), ("commit-without-ack", LOST_ACK), ("resume", 0)):
        command = [sys.executable, "-B", str(Path(__file__).resolve()), "--phase", phase, "--workspace", str(work)]
        observed = subprocess.run(command, check=False)
        if observed.returncode != expected_exit:
            raise RuntimeError(f"{phase}: expected exit {expected_exit}, received {observed.returncode}")
    source_report = read_json(work / "raw-qa.json")
    repaired_report = read_json(work / "repaired-qa.json")
    if len(list(work.glob("*receipt*.json"))) != 1 or (work / "publish-ack.json").exists():
        raise ValueError("Only the recovered receipt should reach the client")
    return {
        "fixture": "synthetic bow blank as an OBJ file with independent contract",
        "phase_exit_codes": {"prepare": 0, "commit_without_ack": LOST_ACK, "new_process_resume": 0},
        "source": source_report, "repaired": repaired_report,
        "prior_approval": read_json(work / "stale-approval-result.json"),
        **read_json(work / "restart-result.json"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Save the reproducible JSON summary")
    parser.add_argument("--workspace", type=Path, help="Keep the evidence in a new directory")
    parser.add_argument("--phase", choices=("prepare", "commit-without-ack", "resume"),
                        help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.phase:
        if not args.workspace:
            parser.error("--phase requires --workspace")
        run_phase(args.phase, args.workspace)
        return
    if args.workspace:
        args.workspace.mkdir(parents=False, exist_ok=False)
        report = demo(args.workspace)
    else:
        with TemporaryDirectory(prefix="lesson51-bow-") as directory:
            report = demo(Path(directory))
    if args.output:
        write_json(args.output, report)
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
