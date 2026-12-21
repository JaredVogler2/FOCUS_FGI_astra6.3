"""Separate physical availability and time-dependent forward projections.

The solver receives a derived copy with the estimated availability encoded
as a release time. The original arrival facts never gain an invented date.
Any appointment or successor conditional on unresolved inputs stays out of
the frozen board. The complete projection and that board are both checked.
"""

from collections import defaultdict, deque
from dataclasses import dataclass, replace

from fleet_intake import require
from fleet_oracle import candidate, forced
from forward_supply import Arrival, ArrivalPolicy, Release, arrivals, releases
from model import Case, Plan, admit, eligible


@dataclass(frozen=True)
class Projection:
    physical: Case
    expected: Case
    parts: tuple[Arrival, ...]
    holds: tuple[Release, ...]
    policy: ArrivalPolicy

    @property
    def changed(self):
        return self.expected is not self.physical


def material_case(c, parts, *, forecast):
    """A dated estimate replaces only its own binary gate in the outlook.

    For a CI baseline its opening, estimates and revalidation inherit the same
    constraint. A real rework SOI retains its own independently recorded key.
    """
    if not parts:
        return c
    by_key = defaultdict(list)
    actual = set(c.receipts)
    for entry in parts:
        k, token = entry.soi, entry.impact
        require(k in c.jobs and c.is_operation(k), "No operation for ETRAC")
        by_key[k].append(entry)
        if not forecast:
            if entry.restricted:
                actual.discard(token)
            else:
                actual.add(token)
    graph = c.inspections
    if graph:
        for k, a in graph.activities.items():
            if a.baseline in by_key:
                by_key[k] = by_key[a.baseline]
    names = {x.impact for x in parts}
    # Impact IDs are specific to one SOI. Shared part numbers are not keys.
    for k, j in c.jobs.items():
        if names.intersection(j.parts):
            require(
                names.intersection(j.parts) <= {x.impact for x in by_key[k]},
                "ETRAC attached to a different SOI",
            )

    def transform(k, j):
        if k not in by_key:
            return j
        inputs = by_key[k]
        if not forecast:
            return replace(
                j, parts=tuple(dict.fromkeys((*j.parts, *(a.impact for a in inputs))))
            )
        used = {a.impact: a.used for a in inputs if a.restricted and a.used is not None}
        if not used:
            return j
        return replace(
            j,
            parts=tuple(t for t in j.parts if t not in used),
            earliest=max(j.earliest, *used.values()),
        )

    jobs = c.jobs.copy()
    for k in by_key:
        jobs[k] = transform(k, jobs[k])
    if graph:
        graph = replace(
            graph,
            originals={k: transform(k, j) for k, j in graph.originals.items()},
            balances={
                k: replace(
                    b,
                    tags=tuple(
                        replace(t, work=jobs[t.key]) if t.key in by_key else t
                        for t in b.tags
                    ),
                )
                for k, b in graph.balances.items()
            },
        )
    return replace(c, jobs=jobs, receipts=frozenset(actual), inspections=graph)


def site_windows(c, holds):
    """Open only explicitly dated constraints, using the latest applicable time."""
    if not holds:
        return c
    schedule = {
        (h.aircraft, h.hold): h.estimated
        for h in holds
        if h.estimated is not None and h.estimated >= c.cutoff
    }
    opening = {}
    rows = []
    for row in c.rows:
        keep = []
        a = row.aircraft
        for reason in row.active_constraints:
            if (a, reason) in schedule:
                opening[a] = max(opening.get(a, c.cutoff), schedule[a, reason])
            else:
                keep.append(reason)
        rows.append(replace(row, active_constraints=tuple(keep)))
    if not opening:
        return c
    return replace(
        c,
        rows=tuple(rows),
        slots=tuple(
            replace(
                s,
                allowed=s.allowed.difference(
                    a for a, t in opening.items() if s.start < t
                ),
            )
            for s in c.slots
        ),
    )


def project(c, material=(), index=None, holds=(), *, policy=ArrivalPolicy()):
    """Compile a fresh planning snapshot. No information after cutoff is admitted."""
    admit(c)
    parts = arrivals(material, index or {}, c.cutoff, c.zone, policy)
    holds = releases(holds, c.cutoff)
    live = {
        (r.aircraft, h)
        for r in c.rows
        if r.status == "in_scope"
        for h in r.active_constraints
    }
    holds = tuple(h for h in holds if (h.aircraft, h.hold) in live)
    physical = material_case(c, parts, forecast=False)
    expected = (
        material_case(physical, parts, forecast=True)
        if any(e.used is not None for e in parts)
        else physical
    )
    expected = site_windows(expected, holds)
    admit(expected)
    return Projection(physical, expected, parts, holds, policy)


def propagate(c, roots):
    """Include successors across aircraft and any mandatory paired observers."""
    if not roots:
        return set()
    follows = defaultdict(list)
    for k, j in eligible(c).items():
        for e in j.parents:
            follows[e.parent].append(k)
    for parent, observer in c.required_pairs:
        follows[observer].append(parent)
    found = set(roots)
    queue = deque(sorted(found))
    while queue:
        for k in follows[queue.popleft()]:
            if k not in found:
                queue.append(k)
                found.add(k)
    return found


def physical_subset(view, plan):
    """Drop all conditional work for an independent, actual-availability proof."""
    c = view.physical
    if not view.changed:
        return plan
    jobs = eligible(c)
    blocked = forced(c, jobs)
    unavailable = propagate(c, blocked.keys() | plan.blocked.keys())
    kept = [b for b in plan.work if b.key not in unavailable]
    for k in unavailable - blocked.keys():
        blocked[k] = (
            "unresolved dependency or cycle"
            if any(e.parent in unavailable for e in jobs[k].parents)
            else "no placement within horizon"
        )
    result = candidate(c, kept, blocked)
    result.crew_choices = {
        k: v for k, v in plan.crew_choices.items() if k not in unavailable
    }
    return result


@dataclass(frozen=True)
class Checked:
    projection: Projection
    forecast: Plan
    firm: Plan
    conditional: frozenset[str]

    @property
    def complete(self):
        return not self.forecast.blocked and None not in self.forecast.finish.values()


def check(view, plan):
    """Reconcile every conditional start, schedule, firm assignment and price."""
    from forward_verify import audit_projection

    firm = physical_subset(view, plan)
    audit_projection(view, plan, firm)
    return Checked(
        view, plan, firm, frozenset(firm.blocked.keys() - plan.blocked.keys())
    )
