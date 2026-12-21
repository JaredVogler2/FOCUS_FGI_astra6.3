"""Independent checks on physical and forecast copies, before publication.

No projection builder, optimizer or decoder imports. Validate the time, part,
scope, calendar and precedence changes against original source facts. The
ordinary schedule verifier checks each census in full, including inspections.
"""

from collections import defaultdict
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from etrac import minute
from model import eligible
from verify import check, verify


def planning_floor(value, cutoff, site, policy):
    instant = datetime.fromtimestamp(cutoff * 60, site)
    date_only = len(value) == 10
    if date_only:
        day = date.fromisoformat(value)
        when = datetime.combine(day, time(), site) + timedelta(
            minutes=policy.date_minute
        )
        check(
            when.utcoffset() == when.replace(fold=1).utcoffset(),
            "Ambiguous date-only ECD",
        )
        proposed = int(when.timestamp()) // 60
        late = day < instant.date()
    else:
        proposed = minute(value)
        late = proposed < cutoff
    if late:
        if policy.overdue_minutes is None:
            return None, False, True
        proposed = cutoff + policy.overdue_minutes
    target = datetime.combine(instant.date() + timedelta(days=21), instant.time(), site)
    check(target.utcoffset() == target.replace(fold=1).utcoffset(), "Ambiguous cap")
    bound = int(target.timestamp()) // 60
    return min(bound, max(cutoff, proposed)), proposed > bound, late


def audit_projection(view, plan, firm):
    actual, projected = view.physical, view.expected
    check(
        replace(
            actual,
            rows=projected.rows,
            jobs=projected.jobs,
            slots=projected.slots,
            inspections=projected.inspections,
        )
        == projected,
        "Changed hard inputs",
    )
    check(actual.jobs.keys() == projected.jobs.keys(), "Changed operation census")
    check(
        len(actual.rows) == len(projected.rows)
        and len(actual.slots) == len(projected.slots),
        "Changed scope or horizon",
    )
    site = ZoneInfo(actual.zone)
    dates, seen = defaultdict(dict), set()
    for p in view.parts:
        check(
            p.impact not in seen
            and p.impact in actual.jobs[p.soi].parts
            and minute(p.recorded_at) <= actual.cutoff
            and minute(p.effective_at) <= actual.cutoff,
            "Unmatched or premature ETRAC",
        )
        seen.add(p.impact)
        restricted = p.actual_arrival is None and p.source_state != "removed"
        check(
            restricted == (p.impact not in actual.receipts),
            "Misstated physical arrival",
        )
        if p.actual_arrival:
            value = p.actual_arrival
            arrival = (
                int(
                    datetime.combine(
                        date.fromisoformat(value), time(), site
                    ).timestamp()
                )
                // 60
                if len(value) == 10
                else minute(value)
            )
            check(
                arrival <= minute(p.recorded_at) <= actual.cutoff,
                "Unconfirmed actual arrival",
            )
        truth = (
            planning_floor(p.ecd, actual.cutoff, site, view.policy)
            if restricted and p.ecd
            else (None, False, False)
        )
        check(
            (p.used, p.capped, p.overdue) == truth, "Unmatched original or capped ECD"
        )
        if p.used is not None:
            dates[p.soi][p.impact] = p.used
    holds = {}
    for h in view.holds:
        key = h.aircraft, h.hold
        check(
            key not in holds and h.recorded <= actual.cutoff,
            "Ambiguous or future hold estimate",
        )
        holds[key] = h.estimated
    opens = {}
    for row, after in zip(actual.rows, projected.rows, strict=True):
        kept = []
        for label in row.active_constraints:
            t = holds.get((row.aircraft, label))
            if t is None or t < actual.cutoff:
                kept.append(label)
            else:
                opens[row.aircraft] = max(opens.get(row.aircraft, actual.cutoff), t)
        check(
            replace(row, active_constraints=tuple(kept)) == after,
            "Missing hold or changed 744",
        )
    for s, t in zip(actual.slots, projected.slots, strict=True):
        allowed = s.allowed - {a for a, opening in opens.items() if s.start < opening}
        check(
            (s == t if allowed == s.allowed else replace(s, allowed=allowed) == t),
            "Loosened calendars or early hold release",
        )
    graph = actual.inspections
    if graph is not None:
        check(
            projected.inspections is not None
            and projected.inspections.activities == graph.activities
            and projected.inspections.revision == graph.revision
            and projected.inspections.deferred == graph.deferred
            and projected.inspections.estimates == graph.estimates
            and projected.inspections.balances.keys() == graph.balances.keys()
            and projected.inspections.originals.keys() == graph.originals.keys(),
            "Changed inspection phases",
        )
        for k, b in graph.balances.items():
            other = projected.inspections.balances[k]
            check(
                len(other.tags) == len(b.tags)
                and replace(other, tags=b.tags) == b
                and all(
                    replace(x, work=y.work) == y
                    for x, y in zip(b.tags, other.tags, strict=True)
                ),
                "Changed inspection source",
            )
        for k, info in graph.activities.items():
            if info.baseline in dates:
                dates[k] = dates[info.baseline]

    def same_job(k, j, other):
        if k not in dates:
            check(j == other, "Unexpected job change")
            return
        gates = dates[k]
        check(
            set(gates) <= set(j.parts)
            and replace(
                j,
                earliest=max([j.earliest, *gates.values()]),
                parts=tuple(t for t in j.parts if t not in gates),
            )
            == other,
            "Changed job or missing material time",
        )

    for k, j in actual.jobs.items():
        same_job(k, j, projected.jobs[k])
    if graph is not None:
        for k, j in graph.originals.items():
            same_job(k, j, projected.inspections.originals[k])
    verify(projected, plan)
    if projected is not actual or firm is not plan:
        verify(actual, firm)
    booked = {b.key: b for b in plan.work}
    ready = {b.key: b for b in firm.work}
    check(all(booked.get(k) == b for k, b in ready.items()), "Firm assignment changed")
    # Even a verified partial subset cannot silently drop a firm assignment.
    # Independently prove every removed booking traces to a physical gate.
    removed = booked.keys() - ready.keys()
    pending = {
        k for k in removed if k not in dates and actual.jobs[k].aircraft not in opens
    }
    if pending:
        pairs = dict(actual.required_pairs)
        while pending:
            before = len(pending)
            justified = removed - pending
            pending = {
                k
                for k in pending
                if pairs.get(k) not in justified
                and all(e.parent not in justified for e in actual.jobs[k].parents)
            }
            check(len(pending) < before, "Unexplained lost firm work")
    for k in dates.keys() & booked.keys():
        check(
            booked[k].start >= max(dates[k].values()) and k not in ready,
            "Early start or conditional work on board",
        )
    check(
        eligible(actual).keys() == booked.keys() | plan.blocked.keys(),
        "Incomplete forecast census",
    )
