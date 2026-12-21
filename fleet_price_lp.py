"""Propose prices for an offline packing relaxation. Optional SciPy dependency.

Maximize a sum of aircraft offsets plus H[W], where each offset must be no
larger than g[a,e] - H[e] + H[e-d]. H is linearly interpolated at cumulative
capacity knots. Test the two endpoints of each constant-price integer interval
and each interior knot shifted by d. H[0] and the first slope may be zero
without loss by subtracting a linear function. This model produces a compact
witness. Only fleet_certificate.certify can give its bound.
"""

from bisect import bisect_left
from itertools import pairwise
import warnings

from fleet_certificate import certify

SCALE = 1_000_000


def propose(instance):
    from scipy.optimize import OptimizeWarning, linprog
    from scipy.sparse import coo_matrix

    points = (0, *instance.capacity)
    width = len(points)
    offsets = len(instance.names)
    # A row contains at most two endpoints per interpolation and one offset.
    rows, cols, values, bounds = [], [], [], []

    def add(index, number):
        if number:
            rows.append(len(bounds))
            cols.append(index)
            values.append(number)

    def interpolate(position, sign):
        i = bisect_left(points, position)
        if points[i] == position:
            add(i, sign)
        else:
            fraction = (position - points[i - 1]) / (points[i] - points[i - 1])
            add(i, sign * fraction)
            add(i - 1, sign * (1 - fraction))

    for i, (size, costs) in enumerate(zip(instance.demand, instance.cost, strict=True)):
        ends = {
            e for x in points for e in (x, x + 1, x + size) if size <= e <= points[-1]
        }
        for e in sorted(ends):
            add(width + i, 1)
            interpolate(e, 1)
            interpolate(e - size, -1)
            bounds.append(costs[bisect_left(points, e) - 1])

    matrix = coo_matrix(
        (values, (rows, cols)), shape=(len(bounds), width + offsets)
    ).tocsc()
    # HiGHS shares a process-wide scheduler across SciPy's LP and MILP
    # interfaces. Use the same worker count in either initialization order.
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            category=OptimizeWarning,
            message=r"Unrecognized options detected: .*threads.*",
        )
        result = linprog(
            [0] * (width - 1) + [-1] * (offsets + 1),
            matrix,
            bounds,
            bounds=[(0, 0)] * 2 + [(None, None)] * (width + offsets - 2),
            method="highs-ds",
            options={"time_limit": 30, "threads": 1},
        )
    if not result.success:
        raise ValueError(f"Relaxation did not solve ({result.status}) {result.message}")
    slopes = [
        round(SCALE * (v - u) / (b - a))
        for (u, v), (a, b) in zip(
            pairwise(result.x[:width]), pairwise(points), strict=True
        )
    ]
    checked = certify(instance, SCALE, slopes)
    return dict(scale=SCALE, slopes=slopes, lower=checked)
