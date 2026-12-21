"""Necessary capacity tests for joint aircraft release prices.

For a small number of distinct prices, enumerate every strictly cheaper
price vector. If a price is flat over several releases, take its *last*
possible release for this test. Push each resulting deadline upstream over
the mandatory FS arcs. A vector is impossible if work forced into any
interval exceeds even the optimistic capacity of a shared crew or tool.
Remove fully occupied intervals from the domains of jobs with choices
outside those intervals. Follow resulting implications across shared
resources and the precedence graph. Keep each surviving latest start.

This never supplies a feasible schedule. Survivors constrain an exact
integer neighborhood, followed by a separate verification of the fleet.
"""

from collections import defaultdict
from itertools import product
from math import prod

from planner import price


def bands_fit(caps, loads):
    """All consecutive-interval cuts, counting multiplicity and simultaneous seats.

    A load is (first, last, seats), inclusive. Holes in the domain are
    ignored, which can miss a cut but cannot invalidate one.
    """
    n = len(caps)
    ending = [[] for _ in range(n)]
    for low, high, count in loads:
        ending[high].append((low, count))
    by_first = [0] * n
    for right, group in enumerate(ending):
        for left, k in group:
            by_first[left] += k
        balance = 0
        for left in range(right, -1, -1):
            balance += caps[left] - by_first[left]
            if balance < 0:
                return False
    return True


class IntervalCapacity:
    """Build optimistic seat inventories once for each interval being searched."""

    def __init__(self, n, lo, hi, x, m):
        self.lo = lo
        self.x = x
        self.keys = sorted(x, key=n.at.__getitem__, reverse=True)
        self.children = {k: tuple(j for j in n.followers[k] if j in x) for k in x}
        self.first = {k: min(x[k]) - lo for k in x}
        self.end = {}
        self.cap = {}
        self.loads = defaultdict(list)
        for k, values in x.items():
            j = n.c.jobs[k]
            self.end[k] = (
                j.aircraft,
                tuple(
                    (s, n.c.slots[s].start + j.minutes)
                    for s in sorted(values, reverse=True)
                ),
            )
            role = (j.roles[0], j.team)
            count = len(m.cohorts[k])
            if role not in self.cap:
                self.cap[role] = [0] * (hi - lo)
            self.loads[role].append((k, count * len(j.roles)))
            if j.tool:
                if j.tool not in self.cap:
                    self.cap[j.tool] = [
                        n.c.slots[t].tools.get(j.tool, 0) - n.tools[t, j.tool]
                        for t in range(lo, hi)
                    ]
                self.loads[j.tool].append((k, count))
        for (t, role, team), capacity in m.pool.items():
            self.cap[role, team][t - lo] = capacity

    def latest(self, deadline):
        last = {}
        for k in self.keys:
            a, turns = self.end[k]
            due = deadline.get(a)
            bound = min(
                (last[child] for child in self.children[k]), default=turns[0][0] + 1
            )
            for t, end in turns:
                if t < bound and (due is None or end <= due):
                    last[k] = t
                    break
            else:
                return None
        for group, demands in self.loads.items():
            if not bands_fit(
                self.cap[group],
                ((self.first[k], last[k] - self.lo, size) for k, size in demands),
            ):
                return None
        return last

    def embed(self, x, picks, m):
        for k, times in x.items():
            bound = len(m.cohorts[k])
            seen = 0
            for t in sorted(times):
                forbidden = [z for z, last in picks if last[k] < t]
                if len(forbidden) == len(picks):
                    m.bounds[times[t]] = 0
                elif len(forbidden) > seen:
                    # At the selected deadline these copies must occupy a
                    # legal slot no later than the propagated last slot.
                    m.constrain(
                        [(col, 1) for pos, col in times.items() if pos >= t]
                        + [(z, bound) for z in forbidden],
                        bound,
                    )
                seen = len(forbidden)


def exclusions(capacities, demands):
    """Intervals whose supply is used up by the work trapped inside them.

    Return a bit mask of tight intervals starting *after* each first
    turn and another of tight intervals ending *before* each last turn.
    A saturated interval cannot serve work lying partly outside it. The
    mandatory load counted to prove saturation excludes any such work.
    """
    n = len(capacities)
    ends = [[] for _ in range(n)]
    for first, last, seats in demands:
        ends[last].append((first, seats))
    suffix, prefix = [0] * n, [0] * n
    by_first = [0] * n
    for right, items in enumerate(ends):
        for first, load in items:
            by_first[first] += load
        free = 0
        for left in range(right, -1, -1):
            free += capacities[left] - by_first[left]
            if free < 0:
                return None
            if free == 0:
                interval = (2 << right) - (1 << left)
                if left:
                    suffix[left - 1] |= interval
                if right + 1 < n:
                    prefix[right + 1] |= interval
    for i in range(1, n):
        prefix[i] |= prefix[i - 1]
        suffix[n - 1 - i] |= suffix[n - i]
    return suffix, prefix


class Limits(IntervalCapacity):
    """Apply precedence and remove fully committed periods for up to five rounds.

    These are necessary conditions. Stopping early can leave extra choices
    for the physical model but cannot authorize an infeasible solution.
    """

    def __init__(self, network, lo, hi, x, m):
        super().__init__(network, lo, hi, x, m)
        self.domains = {
            k: sum(1 << (s - lo) for s in domain) for k, domain in x.items()
        }
        self.parents = {
            k: tuple(e.parent for e in network.c.jobs[k].parents if e.parent in x)
            for k in x
        }

    def reduce(self, deadline):
        d = self.domains.copy()
        for k, (a, turns) in self.end.items():
            if a in deadline and turns[0][1] > deadline[a]:
                d[k] = sum(1 << (t - self.lo) for t, end in turns if end <= deadline[a])
                if not d[k]:
                    return None
        for _ in range(5):
            changed = False
            for k in reversed(self.keys):
                for p in self.parents[k]:
                    v = d[p]
                    d[k] &= -(2 * (v & -v))
                if not d[k]:
                    return None
            for k in self.keys:
                for child in self.children[k]:
                    d[k] &= (1 << (d[child].bit_length() - 1)) - 1
                if not d[k]:
                    return None
            for group, demands in self.loads.items():
                load = [
                    ((d[k] & -d[k]).bit_length() - 1, d[k].bit_length() - 1, seats)
                    for k, seats in demands
                ]
                masks = exclusions(self.cap[group], load)
                if masks is None:
                    return None
                suffix, prefix = masks
                for (k, _), (first, last, _) in zip(demands, load, strict=True):
                    reduced = d[k] & ~(suffix[first] | prefix[last])
                    if not reduced:
                        return None
                    if reduced != d[k]:
                        changed = True
                        d[k] = reduced
            if not changed:
                break
        return d

    def latest(self, deadline):
        d = self.reduce(deadline)
        if d is None:
            return None
        return {k: v.bit_length() - 1 + self.lo for k, v in d.items()}


def releases(n, lo, hi, x, m):
    current = 0
    groups = {}
    for a, due in n.due.items():
        if not lo <= n.ends[a] < hi:
            continue
        current += n.base.penalties[a]
        rule = n.c.rules[a]
        ends = set()
        required = None
        for k in n.air[a]:
            if k in x:
                possible = [n.c.slots[t].start + n.c.jobs[k].minutes for t in x[k]]
            elif k not in m.flexible:
                possible = [n.booked[k].start + n.c.jobs[k].minutes]
            else:
                # An identical operation in its representative's cohort.
                continue
            lower = min(possible)
            required = lower if required is None else max(required, lower)
            ends.update(possible)
        # Later equally-priced ends dominate earlier ones as upper bounds.
        tariffs = {}
        for end in sorted(ends):
            if end >= required:
                tariffs[price(rule, end + rule.lag - due)] = end
        groups[a] = tariffs
    return current, groups


def restrict(n, lo, hi, x, m, *, limit=128):
    """Return maximum possible gain, or None for the general threshold model."""
    current, groups = releases(n, lo, hi, x, m)
    if not groups or current == sum(min(t) for t in groups.values()):
        return 0
    combinations = prod(len(t) for t in groups.values())
    if combinations > limit or combinations * len(x) > 250000:
        return None
    support = Limits(n, lo, hi, x, m)
    choices = []
    for terms in product(*(t.items() for t in groups.values())):
        total = sum(amount for amount, _ in terms)
        if total >= current:
            continue
        m.profiles += 1
        last = support.latest({a: t for a, (_, t) in zip(groups, terms, strict=True)})
        if last is None:
            m.excluded += 1
        else:
            choices.append((total, last))
    if not choices:
        return 0
    base = min(v for v, _ in choices)
    picks = [(m.var(v - base), last) for v, last in choices]
    m.constrain(((i, 1) for i, _ in picks), 1, 1)
    support.embed(x, picks, m)
    return current - base
