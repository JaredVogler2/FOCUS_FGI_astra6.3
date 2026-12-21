"""Backward scheduling of scarce resource demands as a forward-dispatch guide.

This relaxation can use virtual slots outside the real horizon. Its only output
is a priority list. The forward hard-resource decoder decides actual bookings.
"""

from collections import Counter, defaultdict
from heapq import heappop, heappush

from fleet_oracle import qualified


def reverse_targets(n, order, *, all_roles=False):
    jobs = n.jobs
    target = {}
    elapsed = 0
    for a in order:
        elapsed += n.service[a]
        target[a] = round(elapsed / n.step)
    depth = {}
    for k in n.topo:
        depth[k] = max((depth.get(e.parent, 0) for e in jobs[k].parents), default=0) + 1
    # A representative nominal roster is sufficient for ranking. Absences,
    # effective authorizations and rotations are checked on the actual slots.
    sample = n.c.slots[len(n.c.slots) // 2] if n.c.slots else None
    limits = {}
    demands = {}
    for k in n.topo:
        j = jobs[k]
        signature = (j.roles, j.tool, j.team, j.requirements)
        if signature in demands:
            continue
        demand = {}
        for role, count in Counter(j.roles).items():
            normal = n.capacity.get(role, 1)
            group = (role, j.team, j.requirements)
            if group not in limits:
                holders = (
                    sum(
                        qualified(p, role, j, sample.start)
                        for p in sample.roster.values()
                    )
                    if sample
                    else 0
                )
                limits[group] = max(count, min(holders, int(normal)))
            if limits[group] < normal:
                demand[group] = count
            if all_roles or normal < max(n.capacity.values(), default=1):
                demand[role] = count
                limits[role] = max(count, int(normal))
        if j.tool:
            resource = ("tool", j.tool)
            demand[resource] = 1
            limits[resource] = int(n.tools.get(j.tool, 1))
        demands[signature] = tuple(demand.items())
    pressure = defaultdict(Counter)
    pending = []
    unresolved = {}
    upper = {k: target[jobs[k].aircraft] for k in n.topo}

    def push(k):
        heappush(pending, (-upper[k], -depth[k], k))

    for k in n.topo:
        unresolved[k] = sum(child in depth for child in n.followers[k])
        if not unresolved[k]:
            push(k)
    result = {}
    while pending:
        neg, _, k = heappop(pending)
        t = -neg
        j = jobs[k]
        need = demands[j.roles, j.tool, j.team, j.requirements]
        # Only a positive reservation can cause an earlier slot. An impossible
        # task size must not trap this ranking relaxation in an infinite loop.
        while any(pressure[t][r] + d > max(limits[r], d) for r, d in need):
            t -= 1
        for r, d in need:
            pressure[t][r] += d
        result[k] = t
        for edge in j.parents:
            parent = edge.parent
            if parent in unresolved:
                delay = 0 if edge.kind in ("SAME", "SS", "OVERLAP") else 1
                upper[parent] = min(upper[parent], t - delay)
                unresolved[parent] -= 1
                if not unresolved[parent]:
                    push(parent)
    if result.keys() != depth.keys():
        raise ValueError("Incomplete reverse priorities")
    return result
