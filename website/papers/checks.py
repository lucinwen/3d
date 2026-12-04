"""Pure Python 3; synthetic reading exercises, not paper or model reproduction."""
from math import isclose


def close(x, y):
    assert isclose(x, y, abs_tol=1e-9), (x, y)


def relative_order(a, b):
    return (a > b) - (a < b)


def normal_depth(depth, target, dot, mask):
    return mask * (0.5 * abs(depth - target) + 0.2 * (1 - dot))


def quadric_cost(point, planes):
    return sum(sum(a * b for a, b in zip((*point, 1), p, strict=True)) ** 2 for p in planes)


def skin_x(bone_x, weights):
    assert isclose(sum(weights), 1.0)
    return sum(x * w for x, w in zip(bone_x, weights, strict=True))


assert relative_order(0.4, 0.55) == relative_order(4, 9) == -1
assert relative_order(9, 4) == 1
a, b = {1, 2, 3, 4}, {2, 3, 4, 5}
close(len(a & b) / len(a | b), 0.6)
close(normal_depth(0.60, 0.75, 0.5, 1), 0.175)
close(normal_depth(0.60, 0.75, 0.5, 0), 0)
planes = ((1, 0, 0, 0), (0, 1, 0, 0))
close(quadric_cost((0.1, 0.2, 0), planes), 0.05)
close(quadric_cost((0.3, 0, 0), planes), 0.09)
close(quadric_cost((0.1, 0.2, 10), planes), 0.05)
close(skin_x((0.35, 0.25), (0.75, 0.25)), 0.325)
print("PASS: 9 checks over four synthetic reading exercises")
