"""Optimistic, independent fleet cost bound on a fixed set of priced aircraft.

A job consumes a whole slot from each required pool and tool. At every time,
any set of finished aircraft must fit within the cumulative supply of EACH
resource. Relax all other work, choose the largest rate that could already be
retired, then integrate the rate that must remain. Different intervals may
retire different sets. This relaxation makes the result a lower bound.
"""

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from graphlib import TopologicalSorter

from fleet_cost import known_subtotal, priced
from model import eligible, goal


@dataclass(frozen=True)
class Bound:
    aircraft: tuple[str, ...]
    total: int | None
    covered: int | None
    accrued: int | None
    earliest_only: int | None


def release_limits(c, aircraft):
    """Necessary start times. Ignore resource conflicts and use relaxed calendars."""
    jobs = eligible(c)
    relevant = {k for k, j in jobs.items() if j.aircraft in aircraft}
    queue = list(relevant)
    while queue:
        for e in jobs[queue.pop()].parents:
            if e.parent in jobs and e.parent not in relevant:
                relevant.add(e.parent)
                queue.append(e.parent)
    dag = TopologicalSorter()
    for k in relevant:
        dag.add(k, *(e.parent for e in jobs[k].parents if e.parent in relevant))
    starts = [s.start for s in c.slots]
    locks = {b.key: b.start for b in c.locks}
    times = dict(c.completed)
    endings = defaultdict(list)
    for k in dag.static_order():
        j = jobs[k]
        lower = max(c.cutoff, j.earliest, locks.get(k, c.cutoff))
        for edge in j.parents:
            x, y = times[edge.parent]
            if edge.kind in ("FS", "FF", "AFTER"):
                start = y
            else:
                start = x
            lower = max(
                lower,
                start + edge.lag - (j.minutes if edge.kind in ("SF", "FF") else 0),
            )
        idx = bisect_left(starts, lower)
        if idx == len(starts):
            raise ValueError("No horizon for a priced job")
        t = starts[idx]
        times[k] = (t, t + j.minutes)
        endings[j.aircraft].append(t + j.minutes)
    return {a: max(endings[a]) + c.rules[a].lag for a in aircraft}


def capacity(c, aircraft):
    demand = defaultdict(Counter)
    shortest = {}
    for j in eligible(c).values():
        if j.aircraft in aircraft:
            resources = [("pool", r) for r in j.roles]
            if j.tool:
                resources.append(("tool", j.tool))
            for r in resources:
                demand[r][j.aircraft] += 1
                shortest[r] = min(shortest.get(r, j.minutes), j.minutes)
    timeline = defaultdict(Counter)
    for slot in c.slots:
        size = Counter(p.pool for p in slot.roster.values())
        held = Counter(slot.roster[n].pool for n, _ in slot.external)
        for resource, minutes in shortest.items():
            kind, name = resource
            units = (
                size[name] * 85 // 100 - held[name]
                if kind == "pool"
                else slot.tools.get(name, 0)
            )
            if units > 0 and slot.end - slot.start >= minutes:
                timeline[slot.start + minutes][resource] += units
    return demand, timeline


def knapsack(weights, needs):
    """Upper bound on avoided rate, exact per resource for modest rate sums."""
    pairs = [(w, n) for w, n in zip(weights, needs) if w]
    total = sum(w for w, _ in pairs)
    if total > 3000:
        # Rational fractional relaxation. The retired rate must be an integer.
        pairs.sort(key=lambda x: Fraction(x[1], x[0]))

        def relaxed(cap):
            value = 0
            for w, n in pairs:
                if n > cap:
                    return value + w * cap // n
                value += w
                cap -= n
            return value

        return relaxed
    infinity = sum(needs) + 1
    cost = [0] + [infinity] * total
    last = 0
    for w, n in pairs:
        for v in range(last, -1, -1):
            if cost[v] + n < cost[v + w]:
                cost[v + w] = cost[v] + n
        last += w
    # The minimum resource needed for at least v units of avoided rate.
    for v in range(total - 1, -1, -1):
        cost[v] = min(cost[v], cost[v + 1])
    return lambda cap: bisect_right(cost, min(cap, infinity - 1)) - 1


def lower_bound(c, p):
    """Use only after schedule verification. Unknown aircraft remain unpriced."""
    names = tuple(sorted(priced(p)))
    if not names:
        return Bound((), None, None, None, None)
    earliest = release_limits(c, names)
    demand, events = capacity(c, names)
    rows = {r.aircraft: r for r in c.rows}
    tariffs = {}
    boundaries = {c.cutoff, *earliest.values(), *events}
    for a in names:
        rule = c.rules[a]
        anchor = goal(rows[a], c.zone, rule.clock)
        tariffs[a] = [(anchor + offset, rate) for offset, rate in rule.curve]
        boundaries.update(t for t, _ in tariffs[a])

    def cost(a, end):
        previous = 0
        total = 0
        for t, rate in tariffs[a]:
            total += max(0, end - t) * (rate - previous)
            previous = rate
        return total

    accrued = sum(cost(a, c.cutoff) for a in names)
    isolated = sum(cost(a, earliest[a]) for a in names)
    limit = max(s.end for s in c.slots) + max(c.rules[a].lag for a in names)
    times = sorted(t for t in boundaries | {limit} if c.cutoff <= t <= limit)
    available = Counter()
    previous = None
    bound = accrued
    for t, u in zip(times, times[1:]):
        available.update(events[t])
        rates = tuple(
            next((w for x, w in reversed(tariffs[a]) if x <= t), 0) for a in names
        )
        potential = tuple(w if earliest[a] <= t else 0 for w, a in zip(rates, names))
        if potential != previous:
            solvers = {
                r: knapsack(potential, [d[a] for a in names]) for r, d in demand.items()
            }
            previous = potential
        retired = min(f(available[r]) for r, f in solvers.items())
        bound += (u - t) * (sum(rates) - retired)
    if not accrued <= isolated <= bound <= known_subtotal(p):
        raise ValueError("Inconsistent fleet lower bound")
    return Bound(
        names, bound if p.total is not None else None, bound, accrued, isolated
    )
