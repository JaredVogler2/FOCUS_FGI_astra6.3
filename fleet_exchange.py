"""Exact minimum-cost reassignment of compatible aircraft reservation patterns.

This is a restricted neighborhood. A column is an entire set of verified
reservations for one aircraft on all of the shared bottlenecks. It is never
an optimistic completion date or a partially assigned crew. No claim is made
about a better sequence outside the neighborhood.
"""

from collections import defaultdict
from dataclasses import dataclass, replace

from fleet_dispatch import remaining
from fleet_oracle import candidate
from model import Plan
from planner import price


def assignment(cost):
    """Square integer Hungarian algorithm with checked primal and dual values.

    The caller supplies only complete exchange classes, so every edge exists.
    """
    n = len(cost)
    if any(
        len(row) != n or any(type(x) is not int or x < 0 for x in row) for row in cost
    ):
        raise ValueError("Expected a square matrix of nonnegative integer costs")
    u = [0] * (n + 1)
    v = [0] * (n + 1)
    p = [0] * (n + 1)
    link = [0] * (n + 1)
    for start in range(1, n + 1):
        p[0] = start
        seen = set()
        slack = [None] * (n + 1)
        j = 0
        while p[j]:
            seen.add(j)
            i = p[j]
            step = None
            for k in range(1, n + 1):
                if k in seen:
                    continue
                diff = cost[i - 1][k - 1] - u[i] - v[k]
                if slack[k] is None or diff < slack[k]:
                    slack[k] = diff
                    link[k] = j
                if step is None or slack[k] < step:
                    step = slack[k]
                    next_column = k
            for k in range(n + 1):
                if k in seen:
                    u[p[k]] += step
                    v[k] -= step
                else:
                    slack[k] -= step
            j = next_column
        while j:
            before = link[j]
            p[j] = p[before]
            j = before
    chosen = [None] * n
    for j, i in enumerate(p[1:]):
        chosen[i - 1] = j
    bound = sum(u[1:]) + sum(v[1:])
    if (
        sorted(chosen) != list(range(n))
        or any(
            u[i + 1] + v[j + 1] > x
            for i, row in enumerate(cost)
            for j, x in enumerate(row)
        )
        or sum(cost[i][k] for i, k in enumerate(chosen)) != bound
    ):
        raise ValueError("Unproved assignment result")
    return chosen, bound


@dataclass(frozen=True)
class Exchange:
    plan: Plan
    groups: tuple[tuple[str, ...], ...]
    changed: tuple[tuple[str, str], ...]
    conditional_cost: int | None


def exchange(network, incumbent, *, deadline=None):
    """Change only aircraft labels and aligned SOIs. The crew and time stay in place.

    Every member must have an identical ordered graph, eligible slots and hard
    demands. Exclude pins, unpriced work, incident cross-aircraft dependencies,
    external duties naming the aircraft and completed predecessor anchors.
    A permutation preserves all same/different-aircraft transfer tests.
    """
    remaining(deadline)
    n = network
    c = n.c
    fixed = {n.jobs[k].aircraft for k in n.locks}
    fixed.update(a for s in c.slots for _, a in s.external)
    fixed.update(a for a, cost in incumbent.penalties.items() if cost is None)
    for j in n.jobs.values():
        for e in j.parents:
            other = n.jobs.get(e.parent)
            if other is None or other.aircraft != j.aircraft:
                fixed.add(j.aircraft)
                if other is not None:
                    fixed.add(other.aircraft)
    keys = {
        a: tuple(sorted(row.open_jobs)) for a, row in n.rows.items() if a not in fixed
    }
    shapes = defaultdict(list)
    for a in sorted(keys):
        remaining(deadline)
        indices = {k: i for i, k in enumerate(keys[a])}
        jobs = []
        for k in keys[a]:
            j = n.jobs[k]
            edges = tuple(sorted((indices[e.parent], e.kind, e.lag) for e in j.parents))
            jobs.append(
                (
                    j.minutes,
                    j.roles,
                    j.team,
                    j.requirements,
                    j.parts,
                    j.tool,
                    j.earliest,
                    j.latest,
                    j.rework,
                    j.hold,
                    edges,
                    k in n.deferred,
                    k in n.estimates,
                )
            )
        shape = (tuple(a in s.allowed for s in c.slots), tuple(jobs))
        shapes[shape].append(a)
    groups = tuple(tuple(g) for g in shapes.values() if len(g) > 1)
    destinations = {}
    changed = []
    bound = None
    for group in groups:
        remaining(deadline)
        releases = [incumbent.finish[b] - c.rules[b].lag for b in group]
        cost = [
            [price(c.rules[a], end + c.rules[a].lag - n.due[a]) for end in releases]
            for a in group
        ]
        # A one-unit cost improvement outranks any number of tie changes.
        factor = len(group) + 1
        table = [
            [x * factor + (i != j) for j, x in enumerate(row)]
            for i, row in enumerate(cost)
        ]
        columns, certificate = assignment(table)
        bound = (bound or 0) + certificate // factor
        for a, idx in zip(group, columns):
            b = group[idx]
            if a == b:
                continue
            changed.append((a, b))
            destinations.update(zip(keys[b], keys[a], strict=True))
    if not changed:
        return Exchange(incumbent, groups, (), bound)
    work = [
        replace(b, key=destinations[b.key]) if b.key in destinations else b
        for b in incumbent.work
    ]
    proposal = candidate(c, work, incumbent.blocked)
    if sum(proposal.penalties[a] for group in groups for a in group) != bound:
        raise ValueError("Exchange does not realize its conditional optimum")
    return Exchange(proposal, groups, tuple(changed), bound)
