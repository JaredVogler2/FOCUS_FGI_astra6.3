"""Optional exact models for displacement near aircraft release times.

Each slice is a restricted time-indexed MILP. Qualified assignments are
projected out with Hall inequalities. The result is a proposal only. The
entire fleet must be checked independently and repriced before any use.
No constraint or interpretation from this model authorizes release.
"""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from math import isfinite
from time import perf_counter

from fleet_cost import better, compare, known_subtotal
from fleet_deadlines import restrict
from fleet_dispatch import remaining, SearchLimit
from fleet_oracle import candidate, qualified
from model import Booking, goal
from planner import price
from verify import verify


class Outside(Exception):
    """Deliberately leave this part of the incumbent alone."""


@dataclass(frozen=True)
class Slice:
    lo: int
    hi: int
    status: str
    changed: int
    improvement: int
    variables: int
    constraints: int
    nodes: int
    seconds: float
    profiles: int = 0
    excluded: int = 0


@dataclass
class Result:
    plan: object
    slices: tuple[Slice, ...]
    status: str
    seconds: float


def unions(groups, limit=128):
    """Each potential violation has the union of a subset as its neighborhood."""
    sets = set()
    for group in groups:
        if not group:
            raise ValueError("Empty eligible crew set")
        if group in sets:
            continue
        sets.update([old | group for old in sets])
        sets.add(group)
        if len(sets) > limit:
            raise Outside("Many distinct credential combinations")
    return sorted(sets, key=lambda x: (len(x), tuple(sorted(x))))


def assign(seats, keep=()):
    """Exact matching with deterministic paths and original names preferred.

    The key is (job, seat). A multi-person operation consumes distinct names.
    """
    holder = {}
    match = {}
    for root in sorted(seats, key=lambda s: (s not in keep, len(seats[s]), s)):
        old = {}
        queue = deque([root])
        while queue:
            seat = queue.popleft()
            for name in seats[seat]:
                if name in old:
                    continue
                old[name] = seat
                if name not in holder:
                    while True:
                        seat = old[name]
                        before = match.get(seat)
                        match[seat] = name
                        holder[name] = seat
                        if before is None:
                            break
                        name = before
                    break
                queue.append(holder[name])
            else:
                continue
            break
        else:
            raise ValueError("No matching crew after resource checks")
    return match


class Model:
    def __init__(self):
        self.obj = []
        self.bounds = []
        self.cohorts = {}
        self.pool = {}
        self.profiles = 0
        self.excluded = 0
        self.flexible = set()
        self.rows = []
        self.columns = []
        self.values = []
        self.lb = []
        self.ub = []

    def var(self, cost=0, bound=1):
        self.bounds.append(bound)
        self.obj.append(cost)
        return len(self.obj) - 1

    def constrain(self, terms, maximum, minimum=None):
        for column, coefficient in terms:
            self.rows.append(len(self.ub))
            self.columns.append(column)
            self.values.append(coefficient)
        self.ub.append(maximum)
        self.lb.append(-float("inf") if minimum is None else minimum)

    def solve(self, *, nodes, seconds):
        from scipy.optimize import milp, Bounds, LinearConstraint
        from scipy.sparse import coo_matrix
        import numpy as np
        import warnings

        matrix = coo_matrix(
            (self.values, (self.rows, self.columns)),
            shape=(len(self.ub), len(self.obj)),
            dtype=float,
        ).tocsc()
        # SciPy permits forwarding HiGHS' single-thread setting this way.
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message=r"Unrecognized options detected: .*threads.*",
                category=RuntimeWarning,
            )
            solved = milp(
                self.obj,
                integrality=1,
                bounds=Bounds(0, self.bounds),
                constraints=LinearConstraint(matrix, self.lb, self.ub),
                options=dict(
                    presolve=True,
                    time_limit=seconds,
                    node_limit=nodes,
                    mip_rel_gap=0.0,
                    threads=1,
                ),
            )
        count = int(solved.mip_node_count or 0)
        if solved.status == 1:
            return None, count
        if solved.status == 2:
            # No strictly better solution exists inside this slice.
            return False, count
        if not solved.success or solved.status != 0:
            raise ValueError("Restricted solve failed: " + solved.message)
        result = np.rint(solved.x).astype(int)
        actual = matrix @ result
        if (
            not np.all((result >= 0) & (result <= self.bounds))
            or not np.all(actual <= self.ub)
            or not np.all(actual >= self.lb)
            or not isfinite(solved.fun)
            or abs(self.obj @ result - solved.fun) > 1e-3
            or not isfinite(solved.mip_dual_bound)
            or abs(solved.fun - solved.mip_dual_bound) >= 0.5
        ):
            raise ValueError("Non-integral restricted assignment")
        return result, count


def mobile(c, booked, slots):
    """Conservative shift rosters safe for any validated reassignment in a slice.

    Full travel headroom in every slot and the total duty budget for all
    slots are required, including any work fixed elsewhere in the shift.
    A person with an external duty or a tight previous slot is left alone.
    The active set is extended at most to the hard whole-shift ceiling.
    """
    spans = Counter(s.shift for s in c.slots)
    active = defaultdict(set)
    forbidden = set()
    limit = {}
    available = {}
    for s in c.slots:
        if s.shift not in limit:
            count = spans[s.shift]
            limit[s.shift] = {
                n: (p.budget - 15 * (count - 1)) // count for n, p in s.roster.items()
            }
        for n, _ in s.external:
            active[s.shift].add(n)
            forbidden.add((s.shift, n))
    for k, b in booked.items():
        slot = slots[b.start]
        duration = c.jobs[k].minutes
        for n in b.crew:
            active[slot.shift].add(n)
            if duration > limit[slot.shift][n] or slot.start + duration + 15 > slot.end:
                forbidden.add((slot.shift, n))
    for s in c.slots:
        if s.shift in available:
            continue
        present = active[s.shift]
        used = Counter(s.roster[n].pool for n in present)
        size = Counter(p.pool for p in s.roster.values())
        for n, p in sorted(s.roster.items(), key=lambda i: (-len(i[1].holdings), i[0])):
            if n not in present and used[p.pool] < size[p.pool] * 85 // 100:
                present.add(n)
                used[p.pool] += 1
        available[s.shift] = {
            n: limit[s.shift][n]
            for n in sorted(present)
            if (s.shift, n) not in forbidden
        }
    return available


class Neighborhood:
    def __init__(self, c, base, *, profiles=True):
        self.profiles = profiles
        self.c = c
        self.base = base
        self.slots = {s.start: s for s in c.slots}
        pos = {s.start: i for i, s in enumerate(c.slots)}
        self.pos = pos
        self.booked = booked = {b.key: b for b in base.work}
        self.flex = mobile(c, booked, self.slots)
        self.due = {
            r.aircraft: goal(r, c.zone, c.rules[r.aircraft].clock)
            for r in c.rows
            if base.penalties.get(r.aircraft) is not None
        }
        self.ends = defaultdict(int)
        self.air = defaultdict(list)
        self.fixed = fixed = {b.key for b in c.locks}
        self.followers = defaultdict(set)
        self.by_slot = defaultdict(list)
        self.at = {}
        if c.inspections:
            fixed.update(c.inspections.activities)
            fixed.update(c.inspections.balances)
            fixed.update(
                t.key for bal in c.inspections.balances.values() for t in bal.tags
            )
        for k, b in booked.items():
            i = pos[b.start]
            j = c.jobs[k]
            self.by_slot[i].append(k)
            self.at[k] = i
            self.air[j.aircraft].append(k)
            self.ends[j.aircraft] = max(i, self.ends[j.aircraft])
            if (
                j.aircraft not in self.due
                or len(set(j.roles)) != 1
                or any(role.lower() in ("mentor", "lead") for role in j.roles)
                or any(n not in self.flex[c.slots[i].shift] for n in b.crew)
            ):
                fixed.add(k)
            for e in j.parents:
                # For adjacent slices there can be no conflict across their
                # boundaries on zero-lag finish-to-start edges.
                if e.kind not in ("FS", "AFTER") or e.lag:
                    fixed.update((e.parent, k))
                self.followers[e.parent].add(k)
        self.occupied = defaultdict(set)
        self.tools = Counter()
        for k in fixed:
            if k not in booked:
                continue
            i = self.at[k]
            self.occupied[i].update(booked[k].crew)
            if c.jobs[k].tool:
                self.tools[i, c.jobs[k].tool] += 1
        self.rosters = {}

    def options(self, k, i):
        j = self.c.jobs[k]
        s = self.c.slots[i]
        end = s.start + j.minutes
        if (
            j.aircraft not in s.allowed
            or s.start < j.earliest
            or end + 15 > s.end
            or j.latest is not None
            and end > j.latest
            or s.last_start is not None
            and s.start > s.last_start
        ):
            return ()
        group = i, j.roles[0], j.team, j.requirements, j.minutes
        if group not in self.rosters:
            self.rosters[group] = tuple(
                n
                for n, budget in self.flex[s.shift].items()
                if n not in self.occupied[i]
                and j.minutes <= budget
                and qualified(s.roster[n], j.roles[0], j, s.start)
            )
        eligible = self.rosters[group]
        return eligible if len(eligible) >= len(j.roles) else ()

    def windows(self, width, group, after=1, offset=0):
        """End slices near actual priced aircraft releases. All intervals disjoint."""
        ends = sorted({self.ends[a] for a in self.due})
        left = 0
        # A shorter opening group shifts the remaining boundaries. Later
        # passes can reconsider pairs previously split between two windows.
        for i in range(offset or group, len(ends) + group, group):
            if not ends:
                return
            finish = ends[min(i, len(ends)) - 1]
            hi = min(
                finish + 1 + after,
                ends[i] if i < len(ends) else len(self.c.slots),
            )
            lo = max(left, hi - width)
            if lo < hi and lo <= finish:
                yield lo, hi
            left = hi
            if i >= len(ends):
                break

    def bounds(self, key, radius):
        """Inclusive candidate range. Calendar and physical limits still apply."""
        return self.at[key] - radius, self.at[key] + radius

    def families(self, lo, hi, radius):
        """Only aggregate identical, disconnected, ordered copies of a DAG.

        Corresponding tasks have the same resource and release effects, the
        same incumbent slot and exactly the same legal positions after
        accounting for fixed parents and children. Other precedence lies
        within the group. This permits an integral chronological unpacking.
        """
        c = self.c
        members = {
            k for i in range(lo, hi) for k in self.by_slot[i] if k not in self.fixed
        }
        domains = {}
        parents = {}
        for k in sorted(members):
            j = c.jobs[k]
            lower = j.earliest
            upper = j.latest
            related = []
            for edge in j.parents:
                p = edge.parent
                if p in members:
                    related.append(p)
                else:
                    finish = (
                        self.booked[p].start + c.jobs[p].minutes
                        if p in self.booked
                        else c.completed[p][1]
                    )
                    lower = max(lower, finish)
            parents[k] = related
            for child in self.followers[k]:
                if child not in members:
                    stop = self.booked[child].start
                    upper = stop if upper is None else min(upper, stop)
            here = self.at[k]
            left, right = self.bounds(k, radius)
            domain = tuple(
                t
                for t in range(max(lo, left), min(hi, right + 1))
                if c.slots[t].start >= lower
                and (upper is None or c.slots[t].start + j.minutes <= upper)
                and self.options(k, t)
            )
            if here not in domain:
                raise ValueError("Incumbent missing a legal slot")
            domains[k] = domain

        def pattern(k, position):
            j = c.jobs[k]
            return (
                j.aircraft,
                j.roles,
                j.minutes,
                j.requirements,
                j.team,
                j.tool,
                self.at[k],
                domains[k],
                tuple(sorted(position[p] for p in parents[k])),
            )

        grouped = defaultdict(list)
        seen = set()
        for root in sorted(members):
            if root in seen:
                continue
            part = []
            queue = [root]
            while queue:
                k = queue.pop()
                if k in members and k not in seen:
                    seen.add(k)
                    part.append(k)
                    queue.extend(parents[k])
                    queue.extend(self.followers[k])
            part.sort(key=lambda k: (self.at[k], k))
            position = {k: i for i, k in enumerate(part)}
            grouped[tuple(pattern(k, position) for k in part)].append(part)
        return (
            {
                row[0]: row
                for copies in grouped.values()
                for row in zip(*copies, strict=True)
            },
            domains,
        )

    def positions(self, lo, hi, radius, m):
        c = self.c
        x = {}
        resources = defaultdict(lambda: defaultdict(list))
        tools = defaultdict(list)
        cohorts, domains = self.families(lo, hi, radius)
        m.cohorts = cohorts
        m.flexible = set(domains)
        for k, members in cohorts.items():
            j = c.jobs[k]
            choices = x[k] = {}
            size = len(members)
            for t in domains[k]:
                names = self.options(k, t)
                col = choices[t] = m.var(bound=size)
                resources[t, j.roles[0], j.team][frozenset(names)].append(
                    (col, len(j.roles))
                )
                if j.tool:
                    tools[t, j.tool].append((col, 1))
            m.constrain(((col, 1) for col in choices.values()), size, size)
        for group, groups in resources.items():
            pools = unions(groups)
            m.pool[group] = len(pools[-1])
            for pool in pools:
                m.constrain(
                    (
                        term
                        for approved, values in groups.items()
                        if approved <= pool
                        for term in values
                    ),
                    len(pool),
                )
        for (t, tool), terms in tools.items():
            m.constrain(terms, c.slots[t].tools.get(tool, 0) - self.tools[t, tool])
        for k, options in x.items():
            j = c.jobs[k]
            for edge in j.parents:
                p = edge.parent
                if p in x:
                    # Slots never overlap. A parent must use an earlier slot.
                    for t in options:
                        if t <= max(x[p]):
                            terms = [(v, 1) for z, v in options.items() if z <= t]
                            terms.extend((v, -1) for z, v in x[p].items() if z < t)
                            m.constrain(terms, 0)
        return x

    def objective(self, lo, hi, x, m):
        c = self.c
        current = 0
        unavoidable = 0
        for a, due in self.due.items():
            if not lo <= self.ends[a] < hi:
                continue
            rule = c.rules[a]
            current += self.base.penalties[a]
            movable = []
            earliest = 0
            for k in self.air[a]:
                if k in x:
                    possible = {
                        c.slots[t].start + c.jobs[k].minutes: v for t, v in x[k].items()
                    }
                    movable.append(possible)
                    earliest = max(earliest, min(possible))
                elif k not in m.flexible:
                    earliest = max(earliest, self.booked[k].start + c.jobs[k].minutes)
            ends = sorted({t for item in movable for t in item if t > earliest})
            base = price(rule, earliest + rule.lag - due)
            unavoidable += base
            # At a threshold any later operation activates that interval
            # of the actual tariff. Rates may decrease between intervals.
            for end in ends:
                cost = price(rule, end + rule.lag - due)
                if cost > base:
                    col = m.var(cost - base)
                    for item in movable:
                        if max(item) >= end:
                            m.constrain(
                                [(col, -m.bounds[next(iter(item.values()))])]
                                + [(v, 1) for t, v in item.items() if t >= end],
                                0,
                            )
                base = cost
        return current - unavoidable

    def bookings(self, x, chosen, cohorts):
        slots = defaultdict(list)
        for k, positions in x.items():
            # Earliest parent copy i precedes child copy i by the
            # cumulative inequalities. Restore the original named SOIs.
            times = (t for t, col in positions.items() for _ in range(chosen[col]))
            for job, t in zip(cohorts[k], times, strict=True):
                slots[t].append(job)
        updates = {}
        for i, keys in slots.items():
            if all(self.at[k] == i for k in keys):
                continue
            seats = {}
            for k in keys:
                eligible = self.options(k, i)
                for seat, name in enumerate(self.booked[k].crew):
                    seats[k, seat] = (
                        (name,) + tuple(n for n in eligible if n != name)
                        if name in eligible
                        else eligible
                    )
            matching = assign(seats, {s for s in seats if self.at[s[0]] == i})
            for k in keys:
                crew = tuple(
                    matching[k, pos] for pos in range(len(self.c.jobs[k].roles))
                )
                b = Booking(k, self.c.slots[i].start, crew)
                if b != self.booked[k]:
                    updates[k] = b
        return updates

    def solve(self, lo, hi, radius, *, deadline, nodes, seconds):
        tick = perf_counter()
        m = Model()

        def value(status, updates=None, gain=0, visits=0):
            return updates or {}, Slice(
                lo,
                hi,
                status,
                len(updates or {}),
                gain,
                len(m.obj),
                len(m.ub),
                visits,
                round(perf_counter() - tick, 5),
                m.profiles,
                m.excluded,
            )

        try:
            x = self.positions(lo, hi, radius, m)
        except Outside:
            return value("UNSUPPORTED_CREDENTIAL_GROUPS")
        delta = restrict(self, lo, hi, x, m) if self.profiles else None
        if delta is None:
            delta = self.objective(lo, hi, x, m)
        if not delta:
            return value(
                "NO_BETTER_VECTOR" if m.excluded else "NO_IMPROVEMENT_POSSIBLE"
            )
        # Integer penalties dominate every possible move count in this
        # slice. A time change costs one in the final tie-break only.
        m.constrain(((i, v) for i, v in enumerate(m.obj) if v), delta - 1)
        scale = len(m.flexible) + 1
        m.obj = [cost * scale for cost in m.obj]
        for k, choices in x.items():
            for slot, col in choices.items():
                m.obj[col] = int(self.at[k] != slot)
        if sum(m.obj) >= 2**50:
            return value("OUTSIDE_EXACT_COEFFICIENT_RANGE")
        remaining(deadline)
        budget = min(seconds, deadline - perf_counter()) if deadline else seconds
        if budget <= 0:
            raise SearchLimit
        chosen, visits = m.solve(nodes=nodes, seconds=budget)
        if chosen is None:
            return value("LIMIT", visits=visits)
        if chosen is False:
            return value("NO_BETTER_VECTOR", visits=visits)
        gain = delta - int(m.obj @ chosen) // scale
        if gain <= 0:
            raise ValueError("Strict change missing inside a time slice")
        return value(
            "RESTRICTED_OPTIMUM",
            self.bookings(x, chosen, m.cohorts),
            gain,
            visits,
        )


def improve(
    c,
    base,
    *,
    width=16,
    group=1,
    after=1,
    offset=0,
    radius=1,
    nodes=5000,
    seconds=10,
    deadline=None,
    profiles=True,
):
    """Propose the union of independent neighborhoods. Validate it as one plan."""
    if (
        any(type(k) is not int or k < 1 for k in (width, group, radius, nodes))
        or type(offset) is not int
        or not 0 <= offset < group
        or type(after) is not int
        or not 0 <= after < width
        or type(seconds) not in (int, float)
        or not isfinite(seconds)
        or seconds <= 0
        or deadline is not None
        and not isfinite(deadline)
    ):
        raise ValueError("Invalid neighborhood budget")
    tick = perf_counter()
    verify(c, base)
    n = Neighborhood(c, base, profiles=profiles)
    work = dict(n.booked)
    info = []
    status = "COMPLETE"
    try:
        for lo, hi in n.windows(width, group, after, offset):
            remaining(deadline)
            updates, receipt = n.solve(
                lo, hi, radius, deadline=deadline, nodes=nodes, seconds=seconds
            )
            info.append(receipt)
            if receipt.status not in (
                "RESTRICTED_OPTIMUM",
                "NO_BETTER_VECTOR",
                "NO_IMPROVEMENT_POSSIBLE",
            ):
                # Never return a mixture of solved and unsupported slices.
                status = "LIMIT" if receipt.status == "LIMIT" else "UNSUPPORTED"
                break
            work.update(updates)
        remaining(deadline)
    except SearchLimit:
        status = "LIMIT"
    kept = base
    if status == "COMPLETE" and work != n.booked:
        p = candidate(c, work.values(), base.blocked)
        verify(c, p)
        change = compare(base, p)
        if (
            not better(base, p)
            or change.covered_change != -sum(x.improvement for x in info)
            or known_subtotal(p) is None
        ):
            raise ValueError("Unreconciled modeled penalty change")
        if deadline is not None and perf_counter() >= deadline:
            status = "LIMIT"
        else:
            kept = p
    return Result(kept, tuple(info), status, round(perf_counter() - tick, 5))
