"""Offline, bounded job-readiness comparisons. No dispatch or publication path.

Keep the measured schedule, staffing windows, activation, locks and all other
constraints. A trial can change only forecast bookings in a declared set of
jobs, their dependent work and a matched earlier exchange for each displaced
booking. No assumption is evidence of actual clearance.
"""

from bisect import bisect_left
from collections import defaultdict
from dataclasses import replace

from etrac import stamp
from fleet_intake import require
from fleet_oracle import candidate, qualified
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


def fits(duties, slot, crew, job, replaced):
    """Check a substitution in place. The same staff remain on duty."""
    return (
        slot.start >= job.earliest
        and job.aircraft in slot.allowed
        and slot.start + job.minutes <= slot.end
        and (job.latest is None or slot.start + job.minutes <= job.latest)
        and (
            not job.tool
            or job.tool == replaced.tool
            or duties.tools[slot.start, job.tool] < slot.tools.get(job.tool, 0)
        )
        and all(
            qualified(slot.roster[name], role, job, slot.start)
            and duties.possible(name, slot, slot.start, job)
            for name, role in zip(crew, job.roles, strict=True)
        )
    )


class Neighborhood:
    """Keep relatives in chronological order and unrelated delays out.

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
        self.open_seats = defaultdict(list)
        self.starts = [s.start for s in c.slots]
        for key, b in self.booked.items():
            job = c.jobs[key]
            if key not in self.fixed and c.is_operation(key):
                self.open_seats[b.start, job.roles].append(b)
            for edge in job.parents:
                self.children[edge.parent].append((key, edge))
        self.paired = {k for pair in c.required_pairs for k in pair}

    def exchange(self, c, duties, keys, changes, old, s, timing):
        """Fill the vacated slot with a ready SOI. Never delay a donor."""
        job = c.jobs[old.key]
        origin = duties.slots[old.start]
        for later in self.open_seats.get((s.start, job.roles), ()):
            d = later.key
            if d in keys or d in changes or d in self.paired:
                continue
            # If both calendars overlap, an isolated transfer check for each
            # substitution would be insufficient to prove the paired exchange.
            if s.shift == origin.shift and set(later.crew).intersection(old.crew):
                continue
            incoming = c.jobs[d]
            if any(
                edge.kind not in ("FS", "AFTER") for _, edge in self.children.get(d, ())
            ):
                continue
            if not respects(
                incoming,
                old.start,
                {e.parent: timing(e.parent) for e in incoming.parents},
            ):
                continue
            if not (
                fits(duties, origin, old.crew, incoming, job)
                and fits(duties, s, later.crew, job, incoming)
            ):
                continue
            for seat, k, work, removed in (
                (later, old.key, job, incoming),
                (old, d, incoming, job),
            ):
                slot = duties.slots[seat.start]
                if work.tool:
                    duties.tools[seat.start, work.tool] += 1
                if removed.tool:
                    duties.tools[seat.start, removed.tool] -= 1
                for name in seat.crew:
                    duties.spans[slot.shift, name][slot.start] = (
                        slot.start + work.minutes,
                        work.aircraft,
                        slot.end,
                    )
                    duties.owner[slot.start, name] = k
                changes[k] = replace(seat, key=k)
            return True
        return False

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
                ):
                    continue
                tool_full = job.tool and duties.tools[s.start, job.tool] >= s.tools.get(
                    job.tool, 0
                )
                names = None if tool_full else substitute(duties, job, old, s)
                if names:
                    move = Booking(k, s.start, names)
                    transfer(duties, job, old, move)
                    changes[k] = move
                    break
                if not earlier and self.exchange(
                    c, duties, keys, changes, old, s, timing
                ):
                    break
            if need and k not in changes:
                raise NoRepair(
                    "No available or exchangeable booking in the supplied calendars"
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
        affected = self.successors(gates)
        require(
            patch.keys() <= self.booked.keys()
            and not patch.keys() & (self.fixed | self.paired),
            "Changed unknown, protected, paired or frozen work",
        )
        exchangeable = {(b.start, b.crew): k for k, b in patch.items() if k in affected}
        for k, b in patch.items():
            before = self.booked[k]
            if k not in affected:
                donor_for = exchangeable.get((before.start, before.crew))
                require(
                    not earlier
                    and donor_for is not None
                    and c.is_operation(k)
                    and b == replace(self.booked[donor_for], key=k),
                    "Unrelated move is not a reciprocal exchange",
                )
            require(
                k == b.key
                and b.start >= self.until
                and (
                    b.start < before.start
                    if earlier or k not in affected
                    else b.start > before.start
                ),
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
