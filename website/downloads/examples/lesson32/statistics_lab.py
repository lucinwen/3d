"""Audit a paired, stratified comparison using only synthetic family scores."""

import argparse
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import product
import json
import math
from pathlib import Path
import random
from statistics import NormalDist, mean, stdev


@dataclass(frozen=True)
class Pair:
    family_id: str
    stratum: str
    baseline_points: int
    candidate_points: int

    @property
    def delta(self):
        return self.candidate_points - self.baseline_points


FIXTURE = tuple(
    Pair(f"{name}-{index:02d}", name, 75 + index, 75 + index + delta)
    for name, differences in (("routine", (2, 1, 3, 2, 0, 1, 2, 1)), ("rare", (-4, -3, -2, -1)))
    for index, delta in enumerate(differences, start=1)
)
WEIGHTS = {"rare": Fraction(1, 2), "routine": Fraction(1, 2)}


def groups_for(rows, weights):
    if not weights or any(w <= 0 for w in weights.values()) or sum(weights.values()) != 1:
        raise ValueError("weights must be positive and sum to one")
    groups = {stratum: [] for stratum in sorted(weights)}
    seen = set()
    for pair in sorted(rows, key=lambda row: row.family_id):
        if not pair.family_id or pair.family_id in seen:
            raise ValueError("family_id must be present and unique")
        if pair.stratum not in groups:
            raise ValueError("stratum has no declared weight")
        for score in (pair.baseline_points, pair.candidate_points):
            if type(score) is not int or not 0 <= score <= 100:
                raise ValueError("expected a finite integer score in [0, 100]")
        groups[pair.stratum].append(pair.delta)
        seen.add(pair.family_id)
    if any(len(group) < 2 for group in groups.values()):
        raise ValueError("each reachable stratum needs at least two paired families")
    return groups


def target_mean(groups, weights):
    return float(sum(weights[key] * mean(values) for key, values in groups.items()))


def quantile(sorted_values, q):
    position = (len(sorted_values) - 1) * q
    left = math.floor(position)
    right = math.ceil(position)
    return sorted_values[left] + (position - left) * (sorted_values[right] - sorted_values[left])


def stratified_interval(groups, weights, draws, seed, alpha=0.05):
    if draws < 2 or not 0 < alpha < 1:
        raise ValueError("at least two draws and 0 < alpha < 1 required")
    rng = random.Random(seed)
    statistics = []
    for _ in range(draws):
        sample = {key: [rng.choice(values) for _ in values] for key, values in groups.items()}
        statistics.append(target_mean(sample, weights))
    statistics.sort()
    return [quantile(statistics, alpha / 2), quantile(statistics, 1 - alpha / 2)]


def exact_sign_flip(groups, weights):
    terms = tuple(weights[key] * Fraction(delta, len(values)) for key, values in groups.items() for delta in values)
    if len(terms) > 16:
        raise ValueError("fixture exact enumeration is capped at sixteen paired families")
    observed = abs(sum(terms))
    count = 0
    for signs in product((-1, 1), repeat=len(terms)):
        flipped = abs(sum(sign * value for sign, value in zip(signs, terms)))
        count += flipped >= observed
    return {"extreme": count, "assignments": 2 ** len(terms), "two_sided_p": count / (2 ** len(terms))}


def normal_sample_size(sigma_delta, minimum_effect, alpha, power):
    if not all(math.isfinite(x) for x in (sigma_delta, minimum_effect, alpha, power)):
        raise ValueError("planning inputs must be finite")
    if sigma_delta <= 0 or minimum_effect <= 0 or not 0 < alpha < 1 or not 0.5 < power < 1:
        raise ValueError("positive scales, 0 < alpha < 1, and 0.5 < power < 1 required")
    normal = NormalDist()
    z_limit = normal.inv_cdf(1 - alpha / 2) + normal.inv_cdf(power)
    return math.ceil((z_limit * sigma_delta / minimum_effect) ** 2)


def report(rows, draws=4000, seed=32):
    grouped = groups_for(rows, WEIGHTS)
    deltas = [delta for values in grouped.values() for delta in values]
    return {
        "scope": "synthetic paired family-level score comparison",
        "unit": "score points, candidate minus baseline",
        "family_count": len(deltas),
        "strata": {key: {"n": len(values), "mean": mean(values), "sample_sd": stdev(values),
                        "target_weight": float(WEIGHTS[key])} for key, values in grouped.items()},
        "sample_mix_mean": mean(deltas),
        "equal_stratum_target_mean": target_mean(grouped, WEIGHTS),
        "equal_stratum_percentile_ci_95": stratified_interval(grouped, WEIGHTS, draws, seed),
        "bootstrap": {"draws": draws, "seed": seed, "keeps_family_pairs": True},
        "sign_flip_under_joint_sign_invariance": exact_sign_flip(grouped, WEIGHTS),
        "planning_example": {
            "sigma_paired_difference_points": 3.0, "minimum_effect_points": 1.0,
            "two_sided_alpha": 0.05, "target_power": 0.8,
            "complete_pairs_normal_approx": normal_sample_size(3.0, 1.0, 0.05, 0.8),
        },
        "limitations": [
            "only 12 synthetic families, with four rare families",
            "bootstrap coverage is approximate and sign-flip exactness assumes joint sign invariance",
            "the normal planning example is for an unweighted independent paired mean",
            "does not estimate domain drift, missing pairs, production quality, or reviewer dependence",
        ],
    }


def self_test(result):
    assert result["family_count"] == 12
    assert math.isclose(result["sample_mix_mean"], 1 / 6, abs_tol=1e-12)
    assert result["equal_stratum_target_mean"] == -0.5
    assert result["strata"]["rare"]["mean"] == -2.5
    assert result["strata"]["routine"]["mean"] == 1.5
    low, high = result["equal_stratum_percentile_ci_95"]
    assert low < -0.5 < high
    assert result["sign_flip_under_joint_sign_invariance"]["assignments"] == 4096
    assert exact_sign_flip({"x": [1, 1]}, {"x": Fraction(1)})["two_sided_p"] == 0.5
    assert result["planning_example"]["complete_pairs_normal_approx"] == 71
    assert result == report(tuple(reversed(FIXTURE)))
    malformed = (FIXTURE + FIXTURE[:1], (replace(FIXTURE[0], candidate_points=101),) + FIXTURE[1:],
                 tuple(row for row in FIXTURE if row.stratum == "rare"))
    for rows in malformed:
        try:
            groups_for(rows, WEIGHTS)
        except ValueError:
            continue
        raise AssertionError("invalid fixture unexpectedly accepted")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--self-test", action="store_true")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    result = report(FIXTURE)
    if args.self_test:
        self_test(result)
    payload = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8", newline="\n")
    print(payload, end="")


if __name__ == "__main__":
    main()
