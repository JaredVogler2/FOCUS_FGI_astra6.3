"""Isolated shift-miss scenarios for the small, verified role exercise."""

from collections import defaultdict
from dataclasses import replace

from etrac import stamp
from model import eligible
from planner import solve
from verify import verify


def evaluate_misses(c, plan, frozen):
    """Refuse to compare an unrelated forecast to the original shift."""
    verify(c, plan)
    starts = {s.start for s in c.slots if s.shift == c.slots[0].shift}
    if (
        frozen.source.at != c.cutoff
        or any((s.start in starts) != (s.start < frozen.until) for s in c.slots)
        or {
            (a.job, a.aircraft, a.start, a.end, a.crew, a.protected)
            for a in frozen.assignments
        }
        != {
            (
                b.key,
                c.jobs[b.key].aircraft,
                b.start,
                b.start + c.jobs[b.key].minutes,
                b.crew,
                b in c.locks,
            )
            for b in plan.work
            if b.start in starts
        }
    ):
        raise ValueError("Sensitivity input differs from the frozen plan")
    return {a.job: _scenario(c, plan, frozen.until, a.job) for a in frozen.assignments}


def _scenario(c, plan, until, target):
    """Keep independent current bookings exact. Defer the missed chain to the next cut."""
    lead = {b.key: b for b in plan.work if b.start < until}
    if target not in lead:
        raise ValueError("Choose an SOI on this shift's frozen plan.")
    children = defaultdict(set)
    for k in lead:
        for edge in c.jobs[k].parents:
            children[edge.parent].add(k)
    affected, todo = set(), [target]
    while todo:
        k = todo.pop()
        if k not in affected:
            affected.add(k)
            todo.extend(children[k])
    locked = {b.key: b for b in c.locks}
    conflicts = sorted(affected.intersection(locked))
    info = {
        "soi": target,
        "aircraft": c.jobs[target].aircraft,
        "deferred": sorted(affected),
        "protected": conflicts,
        "verified": False,
        "unaffected": len(lead) - len(affected),
        "fleet_delta": None,
        "target_delta": None,
        "delay_minutes": None,
        "release": _time(plan.finish[c.jobs[target].aircraft]),
        "largest_increase": None,
    }
    if conflicts:
        return info | {"outcome": "Protected commitment"}
    kept = {k: b for k, b in lead.items() if k not in affected}
    # Freeze the other current duties. No backfill, overtime, clock credit or new release.
    jobs = c.jobs.copy()
    for k, j in eligible(c).items():
        if k not in kept:
            jobs[k] = replace(j, earliest=max(until, j.earliest))
    alternative = replace(c, jobs=jobs, locks=tuple((locked | kept).values()))
    try:
        proposed = solve(alternative)
    except ValueError as e:
        if str(e) != "unmet protected commitment":
            raise
        return info | {"outcome": "No verified recovery"}
    verify(alternative, proposed)
    # Also check against the original hard constraints, independent of the what-if pins.
    verify(c, proposed)
    if {b for b in proposed.work if b.start < until} != set(kept.values()):
        raise ValueError("Scenario changed independent lead work")
    return info | compare(plan, proposed, info["aircraft"])


def _time(t):
    return stamp(t) if t is not None else None


def compare(before, after, aircraft):
    """Keep unknown aircraft separate. Any complete fleet delta uses identical coverage."""
    if before.finish.keys() != after.finish.keys():
        raise ValueError("Scope changed in sensitivity check")
    effects = []
    known = 0
    released = []
    lost = []
    for a, t in before.finish.items():
        later = after.finish[a]
        difference = None if t is None or later is None else later - t
        price = before.penalties[a]
        new_price = after.penalties[a]
        delta = None if price is None or new_price is None else new_price - price
        known += delta is not None
        if t is None and later is not None:
            released.append(a)
        if t is not None and later is None:
            lost.append(a)
        if t != later or price != new_price or a == aircraft:
            effects.append(
                dict(
                    aircraft=a,
                    release=_time(t),
                    simulated=_time(later),
                    delay_minutes=difference,
                    delta=delta,
                )
            )
    target = next(r for r in effects if r["aircraft"] == aircraft)
    fleet = (
        None
        if before.total is None or after.total is None
        else after.total - before.total
    )
    if lost:
        state = "Release at risk"
    elif any(
        r["delay_minutes"] is not None and r["delay_minutes"] > 0 for r in effects
    ):
        state = "Later release"
    elif target["delta"] is None:
        state = "Unpriced"
    else:
        state = "No modeled delay"
    # A single comparable aircraft is a concrete example of exposure. Summing
    # overlapping miss scenarios would double-count dependent jobs.
    most = max(
        (r for r in effects if r["delta"] is not None and r["delta"] > 0),
        key=lambda r: r["delta"],
        default=None,
    )
    return dict(
        outcome=state,
        verified=True,
        fleet_delta=fleet,
        priced=known,
        fleet_size=len(before.finish),
        effects=effects,
        lost=sorted(lost),
        gained=sorted(released),
        delay_minutes=target["delay_minutes"],
        simulated=target["simulated"],
        target_delta=target["delta"],
        largest_increase=most,
        newly_unplaced=sorted(after.blocked.keys() - before.blocked.keys()),
    )
