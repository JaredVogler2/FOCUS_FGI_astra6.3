"""Physical slack certificates with every other booking held fixed.

A positive value is a feasible delayed start, with a named crew and all scarce
resources. It never authorizes a schedule change. Cross-aircraft edges, tools,
activation, transfers, duty limits and the modeled finish all constrain it.
"""

from bisect import bisect_right
from collections import Counter, defaultdict, deque
from dataclasses import dataclass

from fleet_oracle import candidate, qualified
from model import Booking
from planner import respects
from verify import verify


@dataclass(frozen=True)
class Margin:
    minutes: int | None
    witness: Booking | None = None


class Duties:
    """Sparse per-worker reconstruction. The incoming plan has already been checked."""

    def __init__(self, c, p, *, first_only=False):
        self.slots = {s.start: s for s in c.slots}
        self.spans = defaultdict(dict)
        self.owner = {}
        self.capacity = {}
        self.active = Counter()
        self.tools = Counter()
        first = c.slots[0].shift if c.slots else None
        for s in c.slots:
            if first_only and s.shift != first:
                continue
            if s.shift not in self.capacity:
                pools = Counter(p.pool for p in s.roster.values())
                self.capacity[s.shift] = {
                    role: size * 85 // 100 for role, size in pools.items()
                }
            for name, a in s.external:
                self.spans[s.shift, name][s.start] = (s.end, a, s.end)
                self.owner[s.start, name] = None
        for b in p.work:
            s = self.slots[b.start]
            if first_only and s.shift != first:
                continue
            j = c.jobs[b.key]
            if j.tool:
                self.tools[b.start, j.tool] += 1
            for name in b.crew:
                self.spans[s.shift, name][s.start] = (
                    s.start + j.minutes,
                    j.aircraft,
                    s.end,
                )
                self.owner[s.start, name] = b.key
        for (shift, name), schedule in self.spans.items():
            s = self.slots[next(iter(schedule))]
            self.active[shift, s.roster[name].pool] += 1

    def possible(self, name, slot, remove=None, job=None):
        """Replace one duty in this shift, leaving its neighbors intact."""
        duties = self.spans.get((slot.shift, name), {})
        if job and slot.start != remove and slot.start in duties:
            return False
        spans = [(t, *values) for t, values in duties.items() if t != remove]
        if job:
            spans.append((slot.start, slot.start + job.minutes, job.aircraft, slot.end))
        spans.sort()
        minutes = sum(end - start for start, end, _, _ in spans)
        for (_, end, a, limit), (start, _, other, _) in zip(spans, spans[1:]):
            if end > start:
                return False
            if a != other:
                if end + 15 > min(start, limit):
                    return False
                minutes += 15
        return minutes <= slot.roster[name].budget


def unknown_descendants(c, p):
    """Propagate missing downstream placements or unconfirmed economics upstream."""
    pending = deque()
    parents = {}
    for row in c.rows:
        for k in row.open_jobs:
            if k in p.blocked or p.penalties.get(row.aircraft) is None:
                pending.append(k)
            parents[k] = [e.parent for e in c.jobs[k].parents]
    unknown = set(pending)
    while pending:
        for k in parents.get(pending.popleft(), ()):
            if k in parents and k not in unknown:
                unknown.add(k)
                pending.append(k)
    return unknown


def upper_start(c, p, booked):
    # A fixed first successor is stricter than a floating transitive critical path.
    bounds = {}
    for k in booked:
        j = c.jobs[k]
        a = j.aircraft
        if p.penalties[a] is None:
            continue
        release = p.finish[a] - c.rules[a].lag
        bounds[k] = (
            min(release, j.latest if j.latest is not None else release) - j.minutes
        )
    for child, b in booked.items():
        j = c.jobs[child]
        for e in j.parents:
            k = e.parent
            if k not in bounds:
                continue
            t = b.start
            if len(e.kind) == 2:
                t += (j.minutes if e.kind[1] == "F" else 0) - e.lag
                if e.kind[0] == "F":
                    t -= c.jobs[k].minutes
            elif e.kind == "AFTER":
                t -= c.jobs[k].minutes
            # SAME and OVERLAP require parent start <= child start.
            bounds[k] = min(bounds[k], t)
    return bounds


def substitute(duties, j, b, s):
    """Find an eligible crew for one later slot with all other bookings fixed.

    Each roster member belongs to exactly one pool. Within a pool, fill duties
    that cannot be removed first, then use already active staff before activating
    another person. This checks both shifts when the witness crosses a rotation.
    """
    origin = duties.slots[b.start]
    same = origin.shift == s.shift
    freed = set()
    mandatory = set()
    for name in b.crew:
        if not duties.possible(name, origin, b.start):
            if not same:
                return
            mandatory.add(name)
        if same and len(duties.spans[origin.shift, name]) == 1:
            freed.add(name)
    choices = defaultdict(list)
    demand = Counter(j.roles)
    for name, p in s.roster.items():
        role = p.pool
        if role not in demand or (s.start, name) in duties.owner:
            continue
        if not qualified(p, role, j, s.start):
            continue
        if not duties.possible(
            name, s, b.start if same and name in b.crew else None, j
        ):
            continue
        new = name in freed or (s.shift, name) not in duties.spans
        choices[role].append((name not in mandatory, new, name))
    available = {}
    for role, count in demand.items():
        group = sorted(choices[role])[:count]
        population = duties.active[s.shift, role] - sum(
            s.roster[x].pool == role for x in freed
        )
        if len(group) < count or population + sum(
            new for _, new, _ in group
        ) > duties.capacity[s.shift].get(role, 0):
            return
        available[role] = [name for _, _, name in group]
    crew = tuple(available[r].pop() for r in j.roles)
    if mandatory.issubset(crew):
        return crew


def margins(c, p, keys=None):
    """Latest usable physical delay on the fixed forecast. Missing evidence stays unknown."""
    booked = {b.key: b for b in p.work}
    if keys is None:
        keys = booked.keys()
    fixed = {b.key for b in c.locks}
    bounds = upper_start(c, p, booked)
    unknown = unknown_descendants(c, p)
    duties = Duties(c, p)
    starts = tuple(duties.slots)
    times = {
        **c.completed,
        **{k: (b.start, b.start + c.jobs[k].minutes) for k, b in booked.items()},
    }
    values = {}
    for k in keys:
        b = booked.get(k)
        if b is None or k in unknown:
            values[k] = Margin(None)
            continue
        values[k] = Margin(0)
        if k in fixed:
            continue
        j = c.jobs[k]
        lo = bisect_right(starts, b.start)
        hi = bisect_right(starts, bounds[k])
        for i in range(hi - 1, lo - 1, -1):
            s = c.slots[i]
            if (
                j.aircraft not in s.allowed
                or s.start + j.minutes > s.end
                or (s.last_start is not None and s.start > s.last_start)
                or (j.tool and duties.tools[s.start, j.tool] >= s.tools.get(j.tool, 0))
                or not respects(j, s.start, times)
            ):
                continue
            crew = substitute(duties, j, b, s)
            if crew:
                values[k] = Margin(s.start - b.start, Booking(k, s.start, crew))
                break
    return values


def verify_margin(c, p, key, margin):
    """Independent materialization and full schedule verification of one witness."""
    new = margin.witness
    old = next((b for b in p.work if b.key == key), None)
    if (
        not old
        or not new
        or new.key != key
        or new.start <= old.start
        or new.start - old.start != margin.minutes
    ):
        raise ValueError("Missing or inconsistent delay witness")
    proposal = candidate(c, [new if b.key == key else b for b in p.work], p.blocked)
    verify(c, proposal)
    if proposal.finish != p.finish or proposal.penalties != p.penalties:
        raise ValueError("Slack changes an aircraft finish or penalty")
    return True
