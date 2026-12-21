"""Development-only test of larger release windows and repeat visits.

Starts from the four-method study. Timings here exclude reconstruction of
the development source and do not count toward a deployment decision.
"""

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
import json
from pathlib import Path
from time import perf_counter

from experiments.suffix import source
from fleet_cost import compare, known_subtotal
from fleet_neighborhood import Neighborhood
from fleet_oracle import candidate
from fleet_source import SCENES
from verify import verify


def balance(n, m, x):
    """Redundant equalities on occupied pools to test whether they help.

    If a role's total demand equals the sum of all its optimistic per-slot
    capacities, every slot is full. All moves across every boundary must
    then cancel seat for seat. The original Hall constraints stay in force.
    """
    unused = Counter()
    for (t, role, team), size in m.pool.items():
        unused[role, team] += size
    for k in x:
        j = n.c.jobs[k]
        unused[j.roles[0], j.team] -= len(m.cohorts[k]) * len(j.roles)
    if min(unused.values(), default=0) < 0:
        raise ValueError("Negative capacity on a verified schedule")
    shifts = defaultdict(list)
    for k, choices in x.items():
        j = n.c.jobs[k]
        role = j.roles[0], j.team
        if unused[role]:
            continue
        a = n.at[k]
        for b, col in choices.items():
            if a == b:
                continue
            for t in range(min(a, b), max(a, b)):
                shifts[role, t].append((col, len(j.roles) * (1 if a < b else -1)))
    for crossing in shifts.values():
        m.constrain(crossing, 0, 0)
    return len(shifts)


class Advance(Neighborhood):
    """Give only the last chains extra displacement toward earlier slots."""

    def positions(self, lo, hi, radius, m):
        # Traverse zero-gap predecessors in the current placement. A job that
        # is two turns ahead of its successor should only need to advance one
        # turn when the latter moves up by two. All limits are restrictions.
        extend = set()
        for t in reversed(range(lo, hi)):
            for k in self.by_slot[t]:
                a = self.c.jobs[k].aircraft
                if a in self.due and (
                    self.ends[a] == t
                    or any(
                        child in extend and self.at[child] == t + 1
                        for child in self.followers[k]
                    )
                ):
                    extend.add(k)
        self.advance = extend
        return super().positions(lo, hi, radius, m)

    def bounds(self, key, radius):
        left, right = super().bounds(key, radius)
        return left - int(key in self.advance), right


class Balanced(Neighborhood):
    def positions(self, lo, hi, radius, m):
        x = super().positions(lo, hi, radius, m)
        balance(self, m, x)
        return x


def windows(n, width, group, after, skip):
    if not skip:
        yield from n.windows(width, group, after)
        return
    ends = sorted({n.ends[a] for a in n.due})
    left = 0
    for last in range(skip - 1, len(ends) + group - 1, group):
        actual = min(last, len(ends) - 1)
        limit = ends[actual + 1] if actual + 1 < len(ends) else len(n.c.slots)
        right = min(ends[actual] + 1 + after, limit)
        start = max(left, right - width)
        if start <= ends[actual]:
            yield start, right
        left = right
        if actual == len(ends) - 1:
            break


def screen(
    home, scene, width, radius, group, after, passes, balanced, seconds, advance=None
):
    c, base, row = source(home, scene, before_crew=True)
    start = perf_counter()
    for turn in range(passes):
        tick = perf_counter()
        extra = advance is not None and turn >= advance
        solver = Advance if extra else Balanced if balanced else Neighborhood
        n = solver(c, base)
        working = n.booked.copy()
        slices = []
        ok = True
        for lo, hi in windows(n, width, group, after, turn % group):
            updated, receipt = n.solve(
                lo, hi, radius, deadline=None, nodes=5000, seconds=seconds
            )
            slices.append(asdict(receipt))
            if receipt.status not in (
                "NO_BETTER_VECTOR",
                "RESTRICTED_OPTIMUM",
                "NO_IMPROVEMENT_POSSIBLE",
            ):
                ok = False
                break
            working.update(updated)
        proposed = candidate(c, working.values(), base.blocked) if ok else base
        verify(c, proposed)
        diff = compare(base, proposed)
        if ok and diff.covered_change != -sum(s["improvement"] for s in slices):
            raise ValueError("Different fleet cost")
        yield dict(
            **({"advance": extra} if advance is not None else {}),
            scene=scene,
            pass_number=turn + 1,
            width=width,
            radius=radius,
            group=group,
            after=after,
            offset=turn % group,
            balanced=balanced,
            seconds_cap=seconds,
            starting_forecast=row["forecast"],
            undo_preference=row["crew_id"],
            before=known_subtotal(base),
            after_subtotal=known_subtotal(proposed),
            total=proposed.total,
            delta=asdict(diff),
            seconds=round(perf_counter() - tick, 5),
            cumulative_seconds=round(perf_counter() - start, 5),
            status="COMPLETE" if ok else slices[-1]["status"],
            slices=slices,
        )
        if not ok:
            break
        base = proposed


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scenes", nargs="+", choices=SCENES)
    cli.add_argument(
        "--home", type=Path, default=Path("results/capacity-study/development")
    )
    shapes = cli.add_mutually_exclusive_group()
    shapes.add_argument("--balanced", action="store_true")
    shapes.add_argument(
        "--advance",
        type=int,
        choices=range(0, 6),
        help="Use an additional earlier slot for tight chains after N ordinary passes",
    )
    cli.add_argument("--passes", type=int, choices=range(1, 7), default=1)
    cli.add_argument("--group", type=int, choices=(1, 2, 3), default=2)
    cli.add_argument("--width", type=int, default=30)
    cli.add_argument("--radius", type=int, choices=(1, 2, 3), default=1)
    cli.add_argument("--after", type=int, default=1)
    cli.add_argument("--seconds", type=int, choices=range(1, 21), default=20)
    filters = cli.add_mutually_exclusive_group()
    filters.add_argument("--tight", action="store_true")
    filters.add_argument("--domains", action="store_true")
    args = vars(cli.parse_args())
    from contextlib import nullcontext
    from unittest.mock import patch
    from experiments.propagation import Tight, Envelope

    tight = args.pop("tight")
    domains = args.pop("domains")
    method = Envelope if domains else Tight if tight else None
    with patch("fleet_deadlines.Limits", method) if method else nullcontext():
        for scene in args.pop("scenes"):
            for result in screen(scene=scene, **args):
                print(
                    json.dumps(
                        result
                        | {"tight": tight}
                        | ({"domains": True} if domains else {}),
                        sort_keys=True,
                    ),
                    flush=True,
                )
