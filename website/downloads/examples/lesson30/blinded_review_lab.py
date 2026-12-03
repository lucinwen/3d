"""Illustrate blind scheduling and aggregation using explicitly synthetic votes."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random

SEED = 3017
RATERS = {
    "r01": (4, 2, 1), "r02": (3, 2, 1), "r03": (4, 3, 1),
    "r04": (4, 2, 2), "r05": (2, 4, 3),
}
ANCHORS = (4, 2, 1)
CASES = {
    "character-01": ("character", ("candidate", "candidate", "baseline", "tie")),
    "character-02": ("character", ("baseline", "candidate", "candidate", "candidate")),
    "prop-01": ("prop", ("candidate", "tie", "not_judgeable", "baseline")),
    "prop-02": ("prop", ("baseline", "timeout", "candidate", "tie")),
}
RESPONSE_OPTIONS = {"left", "right", "tie", "not_judgeable", "timeout"}


def calibration():
    """The teaching gate is not a validated qualification rule."""
    errors = {
        rater: sum(abs(observed - expected) for observed, expected in zip(scores, ANCHORS))
        for rater, scores in RATERS.items()
    }
    return errors, [rater for rater, error in errors.items() if error <= len(ANCHORS)]


def make_schedule(seed, raters):
    rng = random.Random(seed)
    if not raters or len(set(raters)) != len(raters) or len(raters) % 2:
        raise ValueError("This toy design requires an even roster of distinct raters")
    order = rng.sample(raters, len(raters))
    case_order = rng.sample(list(CASES), len(CASES))
    public = []
    private = {}

    def token():
        return f"{rng.getrandbits(96):024x}"

    for index, rater in enumerate(order):
        assignments = [(case, (index + offset) % 2 == 0, "primary")
                       for offset, case in enumerate(case_order)]
        rng.shuffle(assignments)
        source_index = rng.randrange(len(assignments) - 2)
        probe_case, original_left, _ = assignments[source_index]
        # Leave at least two intervening trials before a reversed repeat.
        insert_at = rng.randrange(source_index + 3, len(assignments) + 1)
        assignments.insert(insert_at, (probe_case, not original_left, "probe"))
        for position, (case, candidate_left, kind) in enumerate(assignments, start=1):
            trial, left, right = token(), token(), token()
            if trial in private:
                raise ValueError("Trial ID collision")
            public.append({"trial": trial, "rater": rater, "sequence": position,
                           "left_tile": left, "right_tile": right})
            private[trial] = {"asset": case, "stratum": CASES[case][0], "kind": kind,
                              "candidate_side": "left" if candidate_left else "right",
                              "rater": rater}
    return public, private


def synthetic_responses(public, private):
    responses = {}
    for row in public:
        trial = row["trial"]
        key = private[trial]
        preference = CASES[key["asset"]][1][int(row["rater"][1:]) - 1]
        if key["kind"] == "probe" and row["rater"] == "r01" and preference in ("candidate", "baseline"):
            preference = "baseline" if preference == "candidate" else "candidate"
        if preference in ("candidate", "baseline"):
            preference = key["candidate_side"] if preference == "candidate" else (
                "right" if key["candidate_side"] == "left" else "left")
        if preference != "timeout":
            responses[trial] = preference
    return responses


def decode(side, expected_side):
    if side not in RESPONSE_OPTIONS:
        raise ValueError(f"Unsupported response: {side!r}")
    if side in ("left", "right"):
        return "candidate" if side == expected_side else "baseline"
    return side


def div(numerator, denominator):
    return round(numerator / denominator, 6) if denominator else None


def summarize(public, private, responses):
    public_ids = [row["trial"] for row in public]
    if len(set(public_ids)) != len(public_ids) or set(public_ids) != set(private):
        raise ValueError("Public schedule and private mapping must align one-to-one")
    if not responses.keys() <= private.keys():
        raise ValueError("Unexpected scored trial")
    panel, sides, strata = Counter(), Counter(), {}
    primary_by_pair, probe_by_pair = {}, {}
    side_counts = Counter()
    for row in public:
        trial = row["trial"]
        key = private[trial]
        side = responses.get(trial, "timeout")
        choice = decode(side, key["candidate_side"])
        owners = (row["rater"], key["asset"])
        if key["kind"] == "probe":
            probe_by_pair[owners] = choice
            continue
        side_counts[(key["asset"], key["candidate_side"])] += 1
        primary_by_pair[owners] = choice
        panel[choice] += 1
        sides[side] += 1
        strata.setdefault(key["stratum"], Counter())[choice] += 1
    valid_choices = {"candidate", "baseline", "tie"}
    comparable = [(primary_by_pair[pair], vote) for pair, vote in probe_by_pair.items()
                  if primary_by_pair[pair] in valid_choices and vote in valid_choices]
    valid = sum(panel[choice] for choice in valid_choices)
    decisive = panel["candidate"] + panel["baseline"]
    return {
        "primary_planned": len(primary_by_pair),
        "primary_counts": {choice: panel[choice] for choice in
                           ("candidate", "baseline", "tie", "not_judgeable", "timeout")},
        "valid_rate": div(valid, len(primary_by_pair)),
        "candidate_win_all_valid": div(panel["candidate"], valid),
        "candidate_win_decisive": div(panel["candidate"], decisive),
        "candidate_tie_split_score": div(panel["candidate"] + 0.5 * panel["tie"], valid),
        "left_choice_decisive": div(sides["left"], decisive),
        "by_stratum": {name: dict(sorted(counts.items())) for name, counts in sorted(strata.items())},
        "placement_by_asset": {case: {side: side_counts[(case, side)] for side in ("left", "right")}
                               for case in sorted(CASES)},
        "reversed_probe_counts": {"scheduled": len(probe_by_pair), "comparable": len(comparable),
                                  "same_decoded_vote": sum(first == second for first, second in comparable)},
    }


def report(seed=SEED):
    errors, eligible = calibration()
    public, private = make_schedule(seed, eligible)
    responses = synthetic_responses(public, private)
    schedule_payload = json.dumps(public, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    return {
        "scope": "synthetic ratings and opaque tile IDs; no captured human data",
        "seed": seed,
        "schedule_sha256": sha256(schedule_payload).hexdigest(),
        "calibration_anchor_absolute_point_error": errors,
        "eligible_raters": eligible,
        **summarize(public, private, responses),
    }


def self_test():
    result = report()
    assert result == report()
    assert result["schedule_sha256"] != report(SEED + 1)["schedule_sha256"]
    assert result["eligible_raters"] == ["r01", "r02", "r03", "r04"]
    assert result["primary_counts"] == {
        "candidate": 7, "baseline": 4, "tie": 3, "not_judgeable": 1, "timeout": 1
    }
    assert result["candidate_win_all_valid"] == 0.5
    assert result["candidate_win_decisive"] == 0.636364
    assert result["candidate_tie_split_score"] == 0.607143
    assert all(row == {"left": 2, "right": 2} for row in result["placement_by_asset"].values())
    _, roster = calibration()
    public, private = make_schedule(SEED, roster)
    assert all(set(row) == {"trial", "rater", "sequence", "left_tile", "right_tile"} for row in public)
    assert all(decode(side, side) == "candidate" for side in ("left", "right"))
    assert 0 < result["reversed_probe_counts"]["comparable"] <= 4
    assert sum(row["kind"] == "probe" for row in private.values()) == 4
    for rater in roster:
        rows = [row for row in public if row["rater"] == rater]
        probe = next(row for row in rows if private[row["trial"]]["kind"] == "probe")
        probe_card = private[probe["trial"]]
        first = next(row for row in rows if private[row["trial"]]["asset"] == probe_card["asset"]
                     and private[row["trial"]]["kind"] == "primary")
        assert probe["sequence"] - first["sequence"] >= 3
        assert probe_card["candidate_side"] != private[first["trial"]]["candidate_side"]
    for invalid in ({"unexpected": "left"}, {public[0]["trial"]: "always-left"}):
        try:
            summarize(public, private, invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid response was accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.self_test:
        self_test()
    payload = json.dumps(report(args.seed), ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8", newline="\n")
    print(payload, end="")


if __name__ == "__main__":
    main()
