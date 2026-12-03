"""An executable synthetic 3D acceptance harness with replay and bounded repair."""

import argparse
from copy import deepcopy
import hashlib
import json
from math import isfinite
from pathlib import Path


POLICY = "synthetic-surface-v1"
DONE = {"DELIVERED", "NEEDS_HUMAN"}


def digest(document):
    payload = json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def make_request(job_id="square", fixture="duplicate"):
    if not job_id or fixture not in {"clean", "duplicate", "degenerate"}:
        raise ValueError("invalid request")
    return {"job_id": job_id, "fixture": fixture, "policy": POLICY, "repair_limit": 1,
            "expected_previous_release": None, "local_release_allowed": True}


def generate(fixture):
    vertices = [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]]
    faces = [[0, 1, 2], [0, 2, 3]]
    if fixture == "duplicate":
        faces.append([2, 1, 0])
    if fixture == "degenerate":
        faces.append([0, 0, 3])
    return {"units": "m", "frame": "right-handed XYZ with Z up", "vertices": vertices, "faces": faces}


def triangle_area_squared(a, b, c):
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    cross = [u[(i + 1) % 3] * v[(i + 2) % 3] - u[(i + 2) % 3] * v[(i + 1) % 3] for i in range(3)]
    return sum(component ** 2 for component in cross) / 4


def evaluate(mesh):
    issues = set()
    vertices, faces = mesh["vertices"], mesh["faces"]
    vertex_ok = len(vertices) >= 3 and all(len(p) == 3 and all(isfinite(x) for x in p) for p in vertices)
    if mesh["units"] != "m" or mesh["frame"] != "right-handed XYZ with Z up":
        issues.add("coordinate_contract")
    if not vertex_ok:
        issues.add("invalid_position")
    seen = set()
    for face in faces:
        if len(face) != 3 or not all(type(i) is int and 0 <= i < len(vertices) for i in face):
            issues.add("invalid_indices")
            continue
        identity = tuple(sorted(face))
        if identity in seen:
            issues.add("duplicate_triangle")
        seen.add(identity)
        if vertex_ok and triangle_area_squared(*(vertices[i] for i in face)) <= 1e-12:
            issues.add("degenerate_triangle")
    if len(seen) != 2:
        issues.add("expected_two_unique_triangles")
    return {"artifact_sha256": digest(mesh), "ruleset": POLICY,
            "issues": sorted(issues), "pass": not issues}


def deduplicate(mesh):
    result = deepcopy(mesh)
    by_identity = {}
    for face in result["faces"]:
        by_identity.setdefault(tuple(sorted(face)), face)
    result["faces"] = list(by_identity.values())
    return result


def step(state, name, next_stage, payload):
    predecessor = state["events"][-1]["event_sha256"] if state["events"] else None
    event = {"sequence": len(state["events"]) + 1, "stage": name, "next": next_stage,
             "input_sha256": state["request_sha256"], "predecessor_sha256": predecessor,
             "outputs": deepcopy(payload)}
    event["event_sha256"] = digest(event)
    state["events"].append(event)
    state["phase"] = next_stage


def begin(request):
    return {"request_sha256": digest(request), "phase": "PLAN", "events": [], "mesh": None,
            "evidence": None, "repair_count": 0, "release": None}


def checkpoint(state):
    return {"state": deepcopy(state), "envelope_sha256": digest(state)}


def resume(request, snapshot):
    state = deepcopy(snapshot["state"])
    if snapshot["envelope_sha256"] != digest(state) or state["request_sha256"] != digest(request):
        raise ValueError("checkpoint binding mismatch")
    digest_before = None
    for index, event in enumerate(state["events"], start=1):
        body = {key: value for key, value in event.items() if key != "event_sha256"}
        if (event["sequence"] != index or event["predecessor_sha256"] != digest_before
                or event["input_sha256"] != state["request_sha256"] or digest(body) != event["event_sha256"]):
            raise ValueError("event chain mismatch")
        digest_before = event["event_sha256"]
    if state["events"] and state["events"][-1]["next"] != state["phase"]:
        raise ValueError("checkpoint phase mismatch")
    return state


def advance(request, state, releases):
    phase = state["phase"]
    if phase == "PLAN":
        step(state, phase, "GENERATE", {"policy": request["policy"], "repair_limit": request["repair_limit"]})
    elif phase == "GENERATE":
        state["mesh"] = generate(request["fixture"])
        step(state, phase, "PROCESS", {"artifact_sha256": digest(state["mesh"])})
    elif phase == "PROCESS":
        step(state, phase, "VALIDATE", {"artifact_sha256": digest(state["mesh"]), "coordinates": state["mesh"]["frame"]})
    elif phase in {"VALIDATE", "REVALIDATE"}:
        evidence = evaluate(state["mesh"])
        state["evidence"] = evidence
        can_repair = evidence["issues"] == ["duplicate_triangle"] and state["repair_count"] < request["repair_limit"]
        next_phase = "RELEASE" if evidence["pass"] else "REPAIR" if can_repair else "NEEDS_HUMAN"
        step(state, phase, next_phase, evidence)
    elif phase == "REPAIR":
        before = state["evidence"]["artifact_sha256"]
        if before != digest(state["mesh"]):
            raise ValueError("cannot repair a different revision from the reviewed artifact")
        state["mesh"] = deduplicate(state["mesh"])
        state["repair_count"] += 1
        step(state, phase, "REVALIDATE", {"parent_sha256": before, "artifact_sha256": digest(state["mesh"])})
    elif phase == "RELEASE":
        evidence = state["evidence"]
        manifest = {"asset_sha256": digest(state["mesh"]), "evidence_sha256": digest(evidence),
                    "policy": POLICY, "request_sha256": state["request_sha256"]}
        if not evidence["pass"] or manifest["asset_sha256"] != evidence["artifact_sha256"] or evidence["ruleset"] != POLICY:
            raise ValueError("artifact/evidence contract failed")
        candidate = {"manifest": manifest, "release_sha256": digest(manifest)}
        active = releases.get(request["job_id"])
        active_sha = active["release_sha256"] if active else None
        if active == candidate and request["local_release_allowed"]:
            state["release"] = active
            step(state, phase, "DELIVERED", {"idempotent_release_sha256": active_sha})
        elif not request["local_release_allowed"] or active_sha != request["expected_previous_release"]:
            step(state, phase, "NEEDS_HUMAN", {"reason": "release approval or expected pointer mismatch"})
        else:
            releases[request["job_id"]] = candidate
            state["release"] = candidate
            step(state, phase, "DELIVERED", candidate)
    else:
        raise ValueError("unsupported state: " + phase)


def run(request, releases, *, snapshot=None, stop_after=None):
    state = resume(request, snapshot) if snapshot else begin(request)
    for _ in range(12):
        if state["phase"] in DONE:
            return state
        phase = state["phase"]
        advance(request, state, releases)
        if phase == stop_after:
            return state
    raise RuntimeError("bounded transition budget exceeded")


def demo():
    request = make_request()
    releases = {}
    interrupted = run(request, releases, stop_after="VALIDATE")
    snapshot = json.loads(json.dumps(checkpoint(interrupted)))
    restored = run(request, releases, snapshot=snapshot)
    replay = run(request, releases, snapshot=snapshot)
    rejected = run(make_request("bad", "degenerate"), releases)
    conflict_request = make_request("square", "clean")
    conflict = run(conflict_request, releases)
    return {"fixture": "4 generated planar vertices and 2–3 declared triangles",
            "interrupted": interrupted, "resumed": restored, "replay": replay,
            "invalid_geometry": rejected, "pointer_conflict": conflict, "releases": releases}


def self_test(report):
    interrupted, restored, replay = (report[name] for name in ("interrupted", "resumed", "replay"))
    assert interrupted["phase"] == "REPAIR" and interrupted["release"] is None
    assert restored["phase"] == replay["phase"] == "DELIVERED"
    assert restored["events"][:len(interrupted["events"])] == interrupted["events"]
    assert replay["release"] == restored["release"] and restored["repair_count"] == 1
    assert report["invalid_geometry"]["phase"] == report["pointer_conflict"]["phase"] == "NEEDS_HUMAN"
    assert len(report["releases"]) == 1
    candidate = checkpoint(interrupted)
    candidate["state"]["phase"] = "RELEASE"
    try:
        resume(make_request(), candidate)
    except ValueError:
        pass
    else:
        raise AssertionError("tampered checkpoint accepted")
    assert not evaluate(generate("degenerate"))["pass"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = demo()
    if args.self_test:
        self_test(result)
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")


if __name__ == "__main__":
    main()
