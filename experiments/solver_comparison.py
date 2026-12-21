"""Compare HiGHS and CP-SAT on identical development subproblems.

Separate from the end-to-end time budget. Both consumers receive the same
integer matrix, after the same calendar and price filtering. Time includes
conversion, solve and independent fleet verification. A limit discards the
proposal. Solver-specific conflicts and MIP nodes are reported separately.
"""

import argparse
from dataclasses import asdict
from functools import partial
from importlib.metadata import version
import json
from math import isfinite
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from experiments.suffix import source
from fleet_cost import compare, known_subtotal
from fleet_neighborhood import Model, Neighborhood
from fleet_oracle import candidate
from verify import verify
from workload import digest, encode


# Frozen before the second engine was run. Includes the exact wider window
# at which the earlier single-engine development experiment hit its limit.
SAMPLES = (
    ("initial", 36, 62, 1),
    ("initial", 342, 372, 1),
    ("initial", 229, 253, 2),
    ("initial", 348, 372, 2),
    ("busy", 253, 280, 1),
    ("busy", 141, 167, 1),
    ("removal", 367, 397, 1),
    ("removal", 172, 198, 1),
)


def fingerprint(m):
    return digest(
        encode(
            [
                m.rows,
                m.columns,
                m.values,
                m.obj,
                m.bounds,
                [v if isfinite(v) else None for v in m.lb],
                m.ub,
            ]
        )
    )


def sat(m, *, nodes, seconds, full_lp=False):
    """One CP worker and no relative objective tolerance. No incumbent on a limit."""
    import numpy as np
    from ortools.sat.python import cp_model as cp

    model = cp.CpModel()
    x = [model.new_int_var(0, bound, "") for bound in m.bounds]
    by_row = [[] for _ in m.ub]
    for i, j, coefficient in zip(m.rows, m.columns, m.values, strict=True):
        by_row[i].append((j, coefficient))
    for low, high, row in zip(m.lb, m.ub, by_row, strict=True):
        if not row:
            if not low <= 0 <= high:
                return False, 0
            continue
        expression = cp.LinearExpr.weighted_sum(
            [x[k] for k, _ in row], [v for _, v in row]
        )
        if isfinite(low):
            model.add_linear_constraint(expression, low, high)
        else:
            model.add(expression <= high)
    model.minimize(cp.LinearExpr.weighted_sum(x, m.obj))
    solver = cp.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 107
    if full_lp:
        solver.parameters.linearization_level = 2
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.max_number_of_conflicts = nodes
    outcome = solver.solve(model)
    conflicts = solver.num_conflicts
    if outcome in (cp.UNKNOWN, cp.FEASIBLE):
        return None, conflicts
    if outcome == cp.INFEASIBLE:
        return False, conflicts
    if outcome != cp.OPTIMAL:
        raise ValueError("Unexpected SAT status " + str(outcome))
    solution = [solver.value(v) for v in x]
    cost = sum(a * b for a, b in zip(m.obj, solution, strict=True))
    if not (
        all(0 <= v <= maximum for v, maximum in zip(solution, m.bounds, strict=True))
        and all(
            lo <= sum(solution[k] * v for k, v in terms) <= hi
            for lo, hi, terms in zip(m.lb, m.ub, by_row, strict=True)
        )
        and cost == solver.objective_value == solver.best_objective_bound
    ):
        raise ValueError("Unverified SAT vector")
    return np.array(solution, dtype=int), conflicts


def evaluate(n, lo, hi, radius, engine):
    identity = []
    original = {
        "highs": Model.solve,
        "cp-sat": sat,
        "cp-sat-lp": partial(sat, full_lp=True),
    }[engine]

    def measured(m, **kwargs):
        identity.append(fingerprint(m))
        return original(m, **kwargs)

    started = perf_counter()
    with patch.object(Model, "solve", measured):
        changes, result = n.solve(lo, hi, radius, deadline=None, nodes=5000, seconds=20)
    proposed = candidate(n.c, (n.booked | changes).values(), n.base.blocked)
    verify(n.c, proposed)
    diff = compare(n.base, proposed)
    if not (
        diff.comparable
        and not diff.newly_blocked
        and diff.covered_change == -result.improvement
        and len(changes) == result.changed
        and len(identity) <= 1
        and (result.status != "LIMIT" or not changes)
    ):
        raise ValueError("Inconsistent physical trial")
    return dict(
        engine=engine,
        fingerprint=identity or None,
        status=result.status,
        covered_decrease=result.improvement,
        full_decrease=-diff.total_change if diff.total_change is not None else None,
        subtotal=known_subtotal(proposed),
        total=proposed.total,
        moved=sum(n.booked[k].start != b.start for k, b in changes.items()),
        changed=len(changes),
        verified=True,
        window=asdict(result),
        work_unit="MIP nodes" if engine == "highs" else "conflicts",
        seconds=round(perf_counter() - started, 5),
    )


def compare_solvers(home, repeats, full_lp):
    setup = dict(
        scipy=version("scipy"),
        ortools=version("ortools"),
        workers=1,
        seconds_limit=20,
        work_limit=5000,
    )
    scene = None
    for index, (name, lo, hi, radius) in enumerate(SAMPLES):
        if scene != name:
            c, base, row = source(home, name, before_crew=True)
            scene = name
        for rep in range(repeats):
            engines = ("highs", "cp-sat-lp" if full_lp else "cp-sat")
            if (index + rep) % 2:
                engines = tuple(reversed(engines))
            data = []
            for engine in engines:
                outcome = evaluate(Neighborhood(c, base), lo, hi, radius, engine)
                yield dict(
                    case=index,
                    scene=name,
                    repeat=rep,
                    radius=radius,
                    setup=setup,
                    source=row["forecast"],
                    undo=row["crew_id"],
                    **outcome,
                )
                data.append(outcome)
            a, b = data
            if a["fingerprint"] != b["fingerprint"]:
                raise ValueError("Engines received different models")
            if all(r["status"] != "LIMIT" for r in data):
                for key in ("status", "covered_decrease", "moved"):
                    if a[key] != b[key]:
                        raise ValueError("Restricted optima disagree")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--home", type=Path, default=Path("results/capacity-study/development")
    )
    cli.add_argument("--repeats", type=int, choices=(1, 2), default=2)
    cli.add_argument(
        "--full-lp",
        action="store_true",
        help="Compare against CP-SAT using all linear constraints",
    )
    for sample in compare_solvers(**vars(cli.parse_args())):
        print(json.dumps(sample, sort_keys=True), flush=True)
