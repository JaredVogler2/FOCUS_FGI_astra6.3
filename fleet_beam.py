"""Bounded search over aircraft permutations. Only proposes orders for full decoding.

A state retains the cheapest prefix for a given set of aircraft on a virtual
bottleneck. Optional suffix rollout ranks states when the frontier is trimmed.
The relaxation is neither a forecast nor a proof about the physical schedule.
"""

from collections import Counter, defaultdict
from functools import lru_cache
from heapq import nsmallest
from statistics import mean

from fleet_bound import release_limits
from fleet_dispatch import remaining
from planner import price


def demand_units(n, names, resolution):
    """Normalize work on the dominant trade to fractional production slots."""
    demand = defaultdict(Counter)
    for j in n.jobs.values():
        demand[j.aircraft].update(j.roles)
    total = Counter()
    for a in names:
        total.update(demand[a])
    outside = Counter()
    for s in n.c.slots:
        outside.update(s.roster[name].pool for name, _ in s.external)
    supply = {
        r: max(1, n.capacity.get(r, 1) - outside[r] / max(1, len(n.c.slots)))
        for r in total
    }
    role = max(sorted(total), key=lambda r: total[r] / supply[r])
    return tuple(
        max(1, round(demand[a][role] * resolution / supply[role])) for a in names
    )


def beam(n, seed, *, width=96, method="load", deadline=None):
    """Return a complete ordering. Prefix dominance is exact only for the surrogate."""
    if (
        type(width) is not int
        or not 1 <= width <= 2048
        or method not in ("load", "duration")
    ):
        raise ValueError("Invalid ordering search")
    names = tuple(a for a in seed if a not in n.uncertain)
    if len(names) < 2:
        return seed
    if len(names) > 50:
        raise ValueError("Outside bounded fleet scope")
    resolution = 12
    c = n.c
    if method == "load":
        step = (
            mean([b.start - a.start for a, b in zip(c.slots, c.slots[1:])])
            if len(c.slots) > 1
            else n.step
        )
        units = demand_units(n, names, resolution)
    else:
        step = n.step
        units = tuple(max(1, round(n.service[a] * resolution / step)) for a in names)
    earliest = release_limits(c, names)
    rules = [c.rules[a] for a in names]

    @lru_cache(None)
    def cost(i, t):
        a = names[i]
        end = (
            n.start
            + round(step * (t / resolution - 1))
            + n.last_duration[a]
            + rules[i].lag
        )
        return price(rules[i], max(earliest[a], end) - n.due[a])

    # States contain total surrogate cost, spent prefix cost, prefix indices,
    # bitmask, and elapsed bottleneck units. Suffix rollout only orders the beam.
    active = [(0, 0, (), 0, 0)]
    for _ in range(len(names)):
        remaining(deadline)
        pending = {}
        for _, paid, sequence, mask, t in active:
            for i, duration in enumerate(units):
                bit = 1 << i
                if mask & bit:
                    continue
                value = paid + cost(i, t + duration)
                code = mask | bit
                previous = pending.get(code)
                if previous is None or value < previous[0]:
                    pending[code] = (value, sequence + (i,), t + duration)

        def options():
            for used, (paid, seq, t) in pending.items():
                estimate, clock = paid, t
                for i, duration in enumerate(units):
                    if not (used >> i) & 1:
                        clock += duration
                        estimate += cost(i, clock)
                yield estimate, paid, seq, used, t

        active = nsmallest(width, options())
    best = active[0][2]
    return tuple(names[i] for i in best) + tuple(a for a in seed if a in n.uncertain)
