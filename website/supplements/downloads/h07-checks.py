"""Pure Python study cases; does not operate Blender, models, or a server."""
from math import isclose


def barycentric_mix(values, weights):
    assert len(values) == len(weights) and isclose(sum(weights), 1.0)
    return sum(v * w for v, w in zip(values, weights))


def route_gate(section_path_counts):
    if not section_path_counts or min(section_path_counts) < 1:
        return "INSUFFICIENT_COVERAGE"
    return ("FIT_SINGLE_PATH" if max(section_path_counts) == 1
            else "REVIEW_MULTI_PATH")


def recover(state, digest_matches):
    return ("RESUME_FROM_ARTIFACT" if state == "SUCCEEDED" and digest_matches
            else "REVIEW_DIGEST" if state == "SUCCEEDED"
            else "QUERY_OR_WAIT" if state in {"RUNNING", "UNKNOWN"}
            else "RETRY_ONLY_WITH_VALID_IDEMPOTENCY_KEY" if state == "NOT_STARTED"
            else "REVIEW_FAILURE")


def finish_rate(attempts):
    assert attempts
    return sum(s == "ACCEPTED" for s in attempts) / len(attempts)


if __name__ == "__main__":
    assert isclose(barycentric_mix([1, 0.6, 0.2], [0.5, 0.25, 0.25]), 0.7)
    assert route_gate([1, 1, 1]) == "FIT_SINGLE_PATH"
    assert route_gate([1, 3, 1]) == "REVIEW_MULTI_PATH"
    assert route_gate([1, 0, 1]) == "INSUFFICIENT_COVERAGE"
    assert recover("SUCCEEDED", True) == "RESUME_FROM_ARTIFACT"
    assert recover("SUCCEEDED", False) == "REVIEW_DIGEST"
    assert recover("UNKNOWN", False) == "QUERY_OR_WAIT"
    assert finish_rate(["ACCEPTED", "REJECTED", "ERROR", "ACCEPTED"]) == 0.5
    print("8 teaching assertions passed; no Blender, engine or remote job used.")
