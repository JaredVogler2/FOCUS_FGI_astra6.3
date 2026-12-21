"""Diagnostic only. Propagate one delayed start through the frozen order.

One source SOI at a time slips by a shift. Other starts can only get later.
Keep the same dependency relations, crew order and between-aircraft transfers.
This is timing sensitivity, without slot, certification or tool re-optimization.
It is neither a feasible alternative schedule nor a claim about money saved.
"""

from collections import defaultdict
from heapq import heappop, heappush

from fleet_intake import require
from fleet_source import CAL


def predecessors(ctx, minutes):
    """Reverse a gap graph. Nonnegative gaps consume delay along each path."""
    jobs, booked = ctx.case.jobs, ctx.bookings
    reverse = defaultdict(list)
    sequences = defaultdict(list)

    def connect(parent, child, gap):
        require(gap >= 0, "Invalid release or crew sequence in training evidence")
        if gap < minutes:
            reverse[child].append((gap, parent))

    for key, b in booked.items():
        job = jobs[key]
        for name in b.crew:
            # Synthetic rosters have one 480-minute physical window per shift.
            shift = (b.start - ctx.case.cutoff) // CAL.value
            sequences[shift, name].append((b.start, key))
        for edge in job.parents:
            if edge.parent not in booked:
                continue
            parent = booked[edge.parent]
            span = jobs[edge.parent].minutes
            start_gap = b.start - parent.start
            if edge.kind in ("SAME", "OVERLAP"):
                connect(edge.parent, key, start_gap)
                # SAME requires equality. OVERLAP has an exclusive end.
                limit = 0 if edge.kind == "SAME" else span - 1
                connect(key, edge.parent, limit - start_gap)
            elif edge.kind == "AFTER":
                connect(edge.parent, key, start_gap - span)
            else:
                require(
                    edge.kind in ("FS", "SS", "FF", "SF"), "Unsupported time relation"
                )
                gap = start_gap - edge.lag
                if edge.kind[0] == "F":
                    gap -= span
                if edge.kind[1] == "F":
                    gap += job.minutes
                connect(edge.parent, key, gap)

    for rows in sequences.values():
        rows.sort()
        for (first, k), (second, n) in zip(rows, rows[1:]):
            transfer = 15 if jobs[k].aircraft != jobs[n].aircraft else 0
            connect(k, n, second - first - jobs[k].minutes - transfer)
    return reverse


def slip_costs(ctx, lag, increase, *, minutes=CAL.value):
    """Price isolated source slips for the entire fleet using exact marginal tiers.

    The minimum sum of consumed gaps to each aircraft determines its largest
    induced finish delay. Multiple paths to the same aircraft never add twice.
    A missing fleet price or finish suppresses economic ranking everywhere.
    """
    p = ctx.plan
    if p.total is None or any(t is None for t in p.finish.values()):
        return None
    require(type(minutes) is int and minutes > 0, "Use a positive slip")
    reverse = predecessors(ctx, minutes)
    starts = defaultdict(list)
    costs = dict.fromkeys(ctx.bookings, 0)
    for key, b in ctx.bookings.items():
        job = ctx.case.jobs[key]
        gap = p.finish[job.aircraft] - lag[job.aircraft] - (b.start + job.minutes)
        require(gap >= 0, "Job ends beyond the modeled release")
        if gap < minutes:
            starts[job.aircraft].append((gap, key))
    require(set(starts) == set(p.finish), "Missing aircraft release evidence")
    for aircraft, roots in starts.items():
        best = {}
        queue = []
        changes = {}
        for gap, key in roots:
            best[key] = gap
            heappush(queue, (gap, key))
        while queue:
            gap, key = heappop(queue)
            if gap != best[key]:
                continue
            if gap not in changes:
                delta = increase(aircraft, minutes - gap)
                require(delta is not None and delta >= 0, "Unavailable delay price")
                changes[gap] = delta
            costs[key] += changes[gap]
            for used, parent in reverse.get(key, ()):
                proposed = gap + used
                if proposed < best.get(parent, minutes):
                    best[parent] = proposed
                    heappush(queue, (proposed, parent))
    return costs
