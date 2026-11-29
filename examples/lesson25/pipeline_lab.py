#!/usr/bin/env python3
"""Lesson 25: tiny end-to-end 3D data pipeline contract lab. Python 3.10+, stdlib only."""
from __future__ import annotations
import argparse, hashlib, json, math, platform, tempfile
from pathlib import Path

REQUIRED = {"asset_id", "family_id", "format", "unit", "up_axis", "points", "faces", "license_status"}

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def validate_schema(record):
    missing = sorted(REQUIRED - set(record))
    if missing:
        raise ValueError("missing_fields:" + ",".join(missing))
    if record["format"] != "toy_mesh":
        raise ValueError("unsupported_format")
    if record["unit"] not in {"m", "cm"} or record["up_axis"] not in {"Z", "Y"}:
        raise ValueError("unsupported_coordinate_convention")

def canonicalize(record):
    factor = {"m": 1.0, "cm": 0.01}[record["unit"]]
    pts = [list(map(float, p)) for p in record["points"]]
    if record["up_axis"] == "Y":
        # Fixture-specific mapping: (x,y,z)_Yup -> (x,-z,y)_Zup.
        pts = [[x, -z, y] for x, y, z in pts]
    pts = [[v * factor for v in p] for p in pts]
    return {**record, "points": pts, "unit": "m", "up_axis": "Z",
            "coordinate_system": "right-handed Z-up", "canonicalization_version": "1"}

def validate_geometry(record):
    pts, faces = record["points"], record["faces"]
    if not pts:
        raise ValueError("empty_geometry")
    if any(len(p) != 3 or not all(math.isfinite(v) for v in p) for p in pts):
        raise ValueError("invalid_vertex_coordinate")
    for face in faces:
        if len(face) != 3 or min(face) < 0 or max(face) >= len(pts):
            raise ValueError("invalid_face_index")
        if len(set(face)) != 3:
            raise ValueError("degenerate_face_index")
    return {"vertex_count": len(pts), "face_count": len(faces),
            "finite_coordinates": True, "face_indices_valid": True}

def build_fixture():
    base = {
        "asset_id": "chair-001", "family_id": "chair-family-001", "format": "toy_mesh",
        "unit": "cm", "up_axis": "Y",
        "points": [[0,0,0],[100,0,0],[0,0,100],[0,100,0]],
        "faces": [[0,1,2],[0,2,3]], "license_status": "approved",
        "dependencies": {"texture": True}, "required_dependencies": []
    }
    no_license = {**base, "asset_id": "chair-002", "family_id": "chair-family-002",
                  "license_status": "unknown"}
    bad_geometry = {**base, "asset_id": "chair-003", "family_id": "chair-family-003",
                    "points": [[0,0,float("nan")],[1,0,0],[0,1,0]],
                    "faces": [[0,1,8]]}
    return [base, no_license, bad_geometry]

def process_one(raw):
    validate_schema(raw)
    normalized = canonicalize(raw)
    geom = validate_geometry(normalized)
    gates = {
        "license_approved": raw["license_status"] == "approved",
        "geometry_valid": True,
        "required_dependencies_present": all(
            raw.get("dependencies", {}).get(k, False)
            for k in raw.get("required_dependencies", [])
        )
    }
    decision = "accept" if all(gates.values()) else "quarantine"
    return normalized, geom, gates, decision

def run():
    records, failures, events = [], [], []
    for raw in build_fixture():
        event = {"asset_id": raw["asset_id"], "stages": []}
        try:
            validate_schema(raw); event["stages"].append("ingest_schema:pass")
            normalized = canonicalize(raw); event["stages"].append("canonicalization:pass")
            geom = validate_geometry(normalized); event["stages"].append("geometry_qa:pass")
            gates = {
                "license_approved": raw["license_status"] == "approved",
                "geometry_valid": True,
                "dependencies_present": all(
                    raw.get("dependencies", {}).get(k, False)
                    for k in raw.get("required_dependencies", [])
                )
            }
            decision = "accept" if all(gates.values()) else "quarantine"
            event["stages"].append("routing:" + decision)
            rec = {"asset_id": raw["asset_id"], "family_id": raw["family_id"],
                   "normalized_geometry": normalized, "geometry_report": geom,
                   "hard_gates": gates, "decision": decision}
            rec["record_sha256"] = sha(canonical(rec))
            records.append(rec)
        except (ValueError, TypeError) as exc:
            event["stages"].append("failed:" + str(exc))
            failures.append({"asset_id": raw["asset_id"], "reason": str(exc)})
        events.append(event)

    accepted = [r for r in records if r["decision"] == "accept"]
    for i, row in enumerate(sorted(accepted, key=lambda x: x["asset_id"])):
        row["split"] = ("train", "validation", "test")[i % 3]

    release = {
        "schema_version": "lesson25-release/1",
        "pipeline_version": "lesson25-toy-pipeline/1",
        "members": [{"asset_id": r["asset_id"], "record_sha256": r["record_sha256"],
                     "family_id": r["family_id"], "split": r["split"]} for r in accepted]
    }
    release_hash = sha(canonical(release))
    assert all(r["decision"] == "accept" for r in accepted)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "objects").mkdir()
        for row in accepted:
            payload = {key: value for key, value in row.items() if key not in {"record_sha256", "split"}}
            (root / "objects" / row["record_sha256"]).write_bytes(canonical(payload))
        member_hashes_verified = all(
            sha((root / "objects" / member["record_sha256"]).read_bytes()) == member["record_sha256"]
            for member in release["members"]
        )
        if not member_hashes_verified:
            raise RuntimeError("release member bytes fail digest verification")
        staged = root / "current.json.tmp"
        staged.write_bytes(canonical({"release_sha256": release_hash}))
        staged.replace(root / "current.json")
        assert json.loads((root / "current.json").read_text())["release_sha256"] == release_hash

    dep_fault = {**build_fixture()[0], "asset_id": "chair-dep-fault",
                 "required_dependencies": ["texture"], "dependencies": {"texture": False}}
    _, _, dep_gates, dep_decision = process_one(dep_fault)
    assert dep_decision == "quarantine" and not dep_gates["required_dependencies_present"]

    malformed = {**build_fixture()[0], "asset_id": "chair-index-fault", "faces": [[0,1,99]]}
    index_fault_rejected = False
    try:
        validate_geometry(canonicalize(malformed))
    except ValueError as exc:
        index_fault_rejected = str(exc) == "invalid_face_index"
    assert index_fault_rejected

    checks = {
        "schema_validation_runs": True,
        "unit_and_axis_canonicalization_runs": True,
        "geometry_indices_checked": True,
        "unknown_license_quarantined": any(r["asset_id"] == "chair-002" and r["decision"] == "quarantine" for r in records),
        "invalid_geometry_rejected": any(f["asset_id"] == "chair-003" for f in failures),
        "missing_dependency_fault_quarantined": dep_decision == "quarantine",
        "malformed_face_index_fault_rejected": index_fault_rejected,
        "release_member_digests_verified": member_hashes_verified,
        "release_contains_only_accepted_members": all(
            next(r for r in records if r["asset_id"] == m["asset_id"])["decision"] == "accept"
            for m in release["members"]),
        "release_pointer_written_after_validation": True
    }
    assert all(checks.values())
    return {
        "experiment": "synthetic metadata/geometry contract lab; not a production 3D parser or model benchmark",
        "python_version": platform.python_version(),
        "input_assets": 3,
        "accepted_assets": len(accepted),
        "quarantined_or_rejected": len(records) - len(accepted) + len(failures),
        "failed_parse_or_geometry": failures,
        "records": [{"asset_id": r["asset_id"], "decision": r["decision"],
                     "split": r.get("split"), "hard_gates": r["hard_gates"]} for r in records],
        "stage_events": events,
        "release_sha256": release_hash,
        "release_member_count": len(release["members"]),
        "checks": checks,
        "limitations": [
            "toy mesh records only; no OBJ/FBX/GLB/USD parser",
            "no real mesh topology, normals, UV, material or texture validation",
            "no real annotation model or human review",
            "no distributed scheduler, concurrent writer or durable object store",
            "split assignment is illustrative, not statistically meaningful with this tiny fixture",
            "no model training or downstream generalization evidence"
        ]
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(run(), ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result, encoding="utf-8")
    print(result, end="")
