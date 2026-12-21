"""Enforce full completion for FGI finish prerequisites.

The generic relation engine also supports signed offsets in its research
fixtures. A negative lead on a finish-to-start link is outside FGI policy.
A partial-operation report never appears in this interface.
"""

from fleet_intake import require


def check_links(case):
    """Reject an early release on any incoming link to eligible work."""
    for row in case.rows:
        if row.status != "in_scope":
            continue
        for key in row.open_jobs:
            require(key in case.jobs, "Missing eligible SOI")
            for edge in case.jobs[key].parents:
                if edge.kind in ("FS", "AFTER"):
                    require(
                        type(edge.lag) is int
                        and (edge.lag >= 0 if edge.kind == "FS" else edge.lag == 0),
                        "FGI requires full predecessor SOI completion. Review the finish link and its lag.",
                    )


def check_schedule(case, plan):
    """Reconcile the finish of each booked work prerequisite independently.

    The existing verifier checks the rest of the hard constraints, including
    genuine parallel work, approved by explicit concurrency relations. A
    predecessor completed outside the plan requires its as-known finish.
    """
    check_links(case)
    finishes = {}
    for key, (start, end) in case.completed.items():
        require(start <= end <= case.cutoff, "Invalid SOI completion evidence")
        finishes[key] = end
    for booking in plan.work:
        require(booking.key not in finishes, "Duplicate scheduled or completed SOI")
        finishes[booking.key] = booking.start + case.jobs[booking.key].minutes
    links = 0
    for booking in plan.work:
        for edge in case.jobs[booking.key].parents:
            if edge.kind in ("FS", "AFTER"):
                require(
                    edge.parent in finishes, "No completed or scheduled predecessor SOI"
                )
                require(
                    booking.start >= finishes[edge.parent] + edge.lag,
                    "Successor starts before full SOI completion or required wait",
                )
                links += 1
    return links
