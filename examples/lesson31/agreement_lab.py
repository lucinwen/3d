"""Synthetic inter-rater agreement examples. Python 3.10+, standard library."""

import argparse
from itertools import product
import json
import math
from pathlib import Path
import random
from statistics import fmean


def ratio(numerator, denominator, *, scale=0.0):
    if denominator <= 0 or math.isclose(denominator, 0.0, abs_tol=1e-12 * scale):
        return None
    return numerator / denominator


def cohen(pairs, classes, *, quadratic=False):
    if not pairs or len(classes) < 2 or len(set(classes)) != len(classes):
        raise ValueError("paired units and distinct class names required")
    lookup = {name: index for index, name in enumerate(classes)}
    q = len(classes)
    counts = [[0] * q for _ in range(q)]
    for a, b in pairs:
        if a not in lookup or b not in lookup:
            raise ValueError("unexpected category in a paired row")
        counts[lookup[a]][lookup[b]] += 1
    total = len(pairs)
    row = [sum(values) / total for values in counts]
    col = [sum(values) / total for values in zip(*counts)]

    def agreement_weight(a, b):
        if quadratic:
            return 1 - ((a - b) / (q - 1)) ** 2
        return float(a == b)

    observed = math.fsum(agreement_weight(a, b) * counts[a][b] / total
                         for a, b in product(range(q), repeat=2))
    expected = math.fsum(agreement_weight(a, b) * row[a] * col[b]
                         for a, b in product(range(q), repeat=2))
    coefficient = ratio(observed - expected, 1 - expected, scale=1.0)
    return {"observed": observed, "expected": expected, "kappa": coefficient,
            "exact_agreement": sum(counts[i][i] for i in range(q)) / total,
            "pairs": total, "counts": counts, "a_marginal": row, "b_marginal": col,
            "status": "estimated" if coefficient is not None else "degenerate_expected_agreement"}


def fleiss(counts):
    if not counts or len(counts[0]) < 2:
        raise ValueError("at least one row and two categories required")
    q = len(counts[0])
    if any(len(row) != q or any(type(x) is not int or x < 0 for x in row) for row in counts):
        raise ValueError("every category count must be a nonnegative integer")
    totals = {sum(row) for row in counts}
    if len(totals) != 1 or min(totals) < 2:
        raise ValueError("standard Fleiss example requires equal row totals of at least two")
    m = totals.pop()
    denomin = m * (m - 1)
    per_unit = [sum(x * (x - 1) for x in row) / denomin for row in counts]
    observed = fmean(per_unit)
    pooled = [sum(values) / (m * len(counts)) for values in zip(*counts)]
    expected = math.fsum(x * x for x in pooled)
    coefficient = ratio(observed - expected, 1 - expected, scale=1.0)
    return {"votes_per_unit": m, "per_unit_agreement": per_unit, "pooled_marginal": pooled,
            "observed": observed, "expected": expected, "kappa": coefficient,
            "status": "estimated" if coefficient is not None else "degenerate_expected_agreement"}


def icc(scores):
    if len(scores) < 2 or len(scores[0]) < 2:
        raise ValueError("at least two assets and two raters required")
    n, k = len(scores), len(scores[0])
    if any(len(row) != k or any(type(x) not in {int, float} or not math.isfinite(x)
                                for x in row) for row in scores):
        raise ValueError("a complete finite asset-by-rater matrix is required")
    asset = [fmean(row) for row in scores]
    rater = [fmean(col) for col in zip(*scores)]
    grand = fmean(asset)
    mst = k * math.fsum((mean - grand) ** 2 for mean in asset) / (n - 1)
    msr = n * math.fsum((mean - grand) ** 2 for mean in rater) / (k - 1)
    mse = math.fsum((scores[i][j] - asset[i] - rater[j] + grand) ** 2
                    for i, j in product(range(n), range(k))) / ((n - 1) * (k - 1))
    msw = math.fsum((value - mean) ** 2 for row, mean in zip(scores, asset)
                    for value in row) / (n * (k - 1))
    absolute = (msr - mse) / n
    return {
        "assets": n, "raters": k, "model_input": "complete balanced asset-by-rater matrix",
        "mean_squares": {"asset": mst, "rater": msr, "residual": mse, "within": msw},
        "one_way_single": ratio(mst - msw, mst + (k - 1) * msw),
        "one_way_mean": ratio(mst - msw, mst),
        "two_way_absolute_single": ratio(mst - mse, mst + (k - 1) * mse + k * absolute),
        "two_way_absolute_mean": ratio(mst - mse, mst + absolute),
        "two_way_consistency_single": ratio(mst - mse, mst + (k - 1) * mse),
        "two_way_consistency_mean": ratio(mst - mse, mst),
        "rater_mean_range_score_units": max(rater) - min(rater),
    }


def quantile(ordered, p):
    position = p * (len(ordered) - 1)
    lo, hi = math.floor(position), math.ceil(position)
    return ordered[lo] + (position - lo) * (ordered[hi] - ordered[lo])


def family_bootstrap(families, classes, *, repeats=500, seed=1843):
    """Resample independent family blocks, holding named rater pair fixed."""
    if len(families) < 2 or any(not group for group in families) or repeats < 1:
        raise ValueError("at least two nonempty independent clusters and one repeat required")
    rng = random.Random(seed)
    defined = []
    for _ in range(repeats):
        sampled = rng.choices(families, k=len(families))
        pair_rows = [pair for group in sampled for pair in group]
        coefficient = cohen(pair_rows, classes)["kappa"]
        if coefficient is not None:
            defined.append(coefficient)
    defined.sort()
    show_interval = len(defined) >= 2 and len(defined) / repeats >= 0.8
    return {"families": len(families), "resamples": repeats, "defined_resamples": len(defined),
            "undefined_resamples": repeats - len(defined), "seed": seed,
            "illustrative_95_percentile": [quantile(defined, 0.025), quantile(defined, 0.975)]
            if show_interval else None}


def pairs_from_table(counts, classes):
    return [(classes[a], classes[b]) for a, row in enumerate(counts)
            for b, count in enumerate(row) for _ in range(count)]


def make_report():
    labels = ("clear", "defect")
    base = [[60, 60, 60], [68, 68, 68], [74, 74, 74], [78, 78, 78], [85, 85, 85]]
    shifted = [[row[0], row[1] + 5, row[2] + 10] for row in base]
    families = [
        [("clear", "clear"), ("clear", "clear")], [("defect", "defect"), ("defect", "clear")],
        [("clear", "defect"), ("clear", "clear")], [("defect", "defect"), ("defect", "defect")],
        [("clear", "clear"), ("defect", "clear")], [("clear", "clear"), ("defect", "defect")],
    ]
    return {
        "scope": "synthetic teaching fixtures only; no real reviewers, models, or learner submission",
        "cohen_hand_example": cohen(pairs_from_table([[4, 1], [2, 3]], labels), labels),
        "cohen_balanced_94_percent": cohen(pairs_from_table([[47, 3], [3, 47]], labels), labels),
        "cohen_rare_94_percent": cohen(pairs_from_table([[92, 3], [3, 2]], labels), labels),
        "cohen_quadratic_ordinal": cohen([(0, 0), (0, 1), (1, 0), (1, 1), (2, 1), (2, 2)], (0, 1, 2),
                                          quadratic=True),
        "fleiss_hand_example": fleiss([[3, 0], [2, 1], [1, 2], [0, 3]]),
        "icc_perfect": icc(base),
        "icc_systematic_offset": icc(shifted),
        "family_bootstrap_pair_fixed": family_bootstrap(families, labels),
    }


def assert_raises(callback):
    try:
        callback()
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def self_test(report):
    assert math.isclose(report["cohen_hand_example"]["kappa"], 0.4)
    balanced = report["cohen_balanced_94_percent"]
    rare = report["cohen_rare_94_percent"]
    assert balanced["exact_agreement"] == rare["exact_agreement"] == 0.94
    assert math.isclose(balanced["kappa"], 0.88)
    assert math.isclose(rare["kappa"], 7 / 19)
    assert cohen([("a", "a")] * 4, ("a", "b"))["kappa"] is None
    assert cohen([("a", "b"), ("b", "a")], ("a", "b"))["kappa"] == -1
    assert math.isclose(fleiss([[3, 0], [2, 1], [1, 2], [0, 3]])["kappa"], 1 / 3)
    assert_raises(lambda: fleiss([[2, 1], [0, 2]]))
    assert_raises(lambda: fleiss([[2.0, 1], [0, 3]]))
    assert_raises(lambda: cohen([("a", "unknown")], ("a", "b")))
    perfect = report["icc_perfect"]
    offset = report["icc_systematic_offset"]
    assert all(value == 1 for key, value in perfect.items() if key.startswith(("one_way", "two_way")))
    assert offset["two_way_consistency_single"] == 1
    assert 0 < offset["two_way_absolute_single"] < offset["two_way_absolute_mean"] < 1
    assert icc([[0, 0], [0, 0]])["two_way_absolute_single"] is None
    assert icc([[2, 0], [0, 2], [2, 0], [0, 2]])["two_way_consistency_single"] < 0
    assert_raises(lambda: icc([[0, 0], [1, float("nan")]]))
    assert_raises(lambda: icc([[0, 0], [1]]))
    degenerate = [[("a", "a")], [("a", "a")]]
    assert family_bootstrap(degenerate, ("a", "b"), repeats=10)["illustrative_95_percentile"] is None
    family_result = report["family_bootstrap_pair_fixed"]
    assert family_result["defined_resamples"] + family_result["undefined_resamples"] == 500


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = make_report()
    if args.self_test:
        self_test(report)
    serialized = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(serialized, encoding="utf-8", newline="\n")
    print(serialized, end="")


if __name__ == "__main__":
    main()
