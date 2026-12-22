"""Offline, bounded job-readiness comparisons. No dispatch or publication path.

Keep the measured schedule, staffing windows, activation, locks and all other
constraints. A trial can change only forecast bookings in a declared set of
jobs and their dependent work. No assumption is evidence of actual clearance.
"""

from bisect import bisect_left
from collections import defaultdict
from dataclasses import replace

from etrac import stamp
from fleet_intake import require
from fleet_oracle import candidate
from fleet_slack import Duties, substitute
from forward_projection import check, material_case, site_windows
from forward_supply import estimate
from model import Booking
from planner import respects


class NoRepair(Exception):
    """The bounded repair did not produce a complete, verifiable placement."""


def expedited(view, impact):
    """Move only the assumed ECD to the cutoff, retaining the actual part gate."""
    one = [x for x in view.parts if x.impact == impact]
    require(
        len(one) == 1 and one[0].restricted and one[0].used is not None,
        "Expedite requires one unresolved, dated impact",
    )
    c = view.physical
    projected = stamp(c.cutoff)
    used, capped, overdue = estimate(projected, c.cutoff, c.zone, view.policy)
    alt = replace(one[0], ecd=projected, used=used, capped=capped, overdue=overdue)
    parts = tuple(alt if p.impact == impact else p for p in view.parts)
    derived = site_windows(material_case(c, parts, forecast=True), view.holds)
    return replace(view, expected=derived, parts=parts)


def transfer(duties, job, old, new):
    for b, sign in ((old, -1), (new, 1)):
        s = duties.slots[b.start]
        if job.tool:
            duties.tools[b.start, job.tool] += sign
        for name, role in zip(b.crew, job.roles, strict=True):
            key = s.shift, name
            entries = duties.spans[key]
            if sign < 0:
                del duties.owner[b.start, name]
                del entries[b.start]
                if not entries:
                    del duties.spans[key]
                    duties.active[s.shift, role] -= 1
            else:
                if not entries:
                    duties.active[s.shift, role] += 1
                entries[b.start] = (b.start + job.minutes, job.aircraft, s.end)
                duties.owner[b.start, name] = b.key


class Neighborhood:
    """Keep relatives in chronological order and all unrelated work fixed.

    Dedicated lead/mentor roles, inspection gates and crew eligibility still
    apply. Only finish-gated chains can be moved by this local algorithm. A
    synchronized group, insufficient room or fixed conflict has no quoted cost.
    """

    def __init__(self, view, plan, span):
        self.view = view
        self.plan = plan
        c = view.expected
        self.until = c.cutoff + span
        self.booked = {b.key: b for b in plan.work}
        self.fixed = {b.key for b in plan.work if b.start < self.until} | {
            b.key for b in c.locks
        }
        self.children = defaultdict(list)
        self.starts = [s.start for s in c.slots]
        for key in self.booked:
            for edge in c.jobs[key].parents:
                self.children[edge.parent].append((key, edge))
        self.paired = {k for pair in c.required_pairs for k in pair}

    def successors(self, roots):
        seen = set(roots)
        todo = list(seen)
        while todo:
            for k, _ in self.children.get(todo.pop(), ()):
                if k not in seen:
                    seen.add(k)
                    todo.append(k)
        return seen

    def solve(self, view, gates, *, earlier=False):
        """Return a sparse booking patch, including every displaced successor."""
        require(
            gates.keys() <= self.booked.keys()
            and all(type(x) is int for x in gates.values()),
            "Invalid readiness assumption",
        )
        c = view.expected
        keys = self.successors(gates)
        changes = {}
        duties = None

        def timing(k):
            if k in self.booked:
                t = changes.get(k, self.booked[k]).start
                return t, t + c.jobs[k].minutes
            return c.completed[k]

        for k in sorted(keys, key=lambda x: (self.booked[x].start, x)):
            job, old = c.jobs[k], self.booked[k]
            parents = {e.parent: timing(e.parent) for e in job.parents}
            floor = max(job.earliest, gates.get(k, 0))
            need = old.start < floor or not respects(job, old.start, parents)
            if not need and not earlier:
                continue
            edges = list(job.parents) + [e for _, e in self.children.get(k, ())]
            if (
                k in self.fixed
                or k in self.paired
                or any(e.kind not in ("FS", "AFTER") or e.lag < 0 for e in edges)
            ):
                if need:
                    raise NoRepair(
                        "A protected, frozen or synchronized booking would have to move"
                    )
                continue
            lo = max(
                [
                    floor,
                    self.until,
                    *(parents[e.parent][1] + e.lag for e in job.parents),
                ]
            )
            if not earlier:
                lo = max(lo, old.start)
            if not need and lo >= old.start:
                continue
            if duties is None:
                duties = Duties(c, self.plan)
            for s in c.slots[bisect_left(self.starts, lo) :]:
                if earlier and s.start >= old.start:
                    break
                if job.latest is not None and s.start + job.minutes > job.latest:
                    break
                if (
                    job.aircraft not in s.allowed
                    or s.start + job.minutes > s.end
                    or (s.last_start is not None and s.start > s.last_start)
                    or (
                        job.tool
                        and duties.tools[s.start, job.tool] >= s.tools.get(job.tool, 0)
                    )
                ):
                    continue
                names = substitute(duties, job, old, s)
                if names:
                    move = Booking(k, s.start, names)
                    transfer(duties, job, old, move)
                    changes[k] = move
                    break
            if need and k not in changes:
                raise NoRepair(
                    "No room in the supplied calendars with other work held fixed"
                )
        return changes

    def verify_patch(self, view, gates, patch, *, earlier=False):
        """An independent full verification, including removed conditional work."""
        c = view.expected
        require(
            self.plan.blocked == {}
            and gates.keys() <= self.booked.keys()
            and all(type(t) is int for t in gates.values()),
            "Incomplete opening or assumptions",
        )
        require(view.physical == self.view.physical, "Physical evidence changed")
        require(
            patch.keys() <= self.successors(gates) and not patch.keys() & self.fixed,
            "Changed unrelated, protected or frozen work",
        )
        for k, b in patch.items():
            before = self.booked[k]
            require(
                k == b.key
                and b.start >= self.until
                and (b.start < before.start if earlier else b.start > before.start),
                "Invalid booking direction",
            )
        result = candidate(c, [patch.get(b.key, b) for b in self.plan.work], {})
        by_key = {b.key: b for b in result.work}
        require(
            self.booked.keys() == by_key.keys()
            and all(by_key[k].start >= t for k, t in gates.items()),
            "Unmet readiness assumption",
        )
        checked = check(view, result)
        require(
            checked.complete and result.finish.keys() == self.plan.finish.keys(),
            "Forecast coverage changed",
        )
        return result
