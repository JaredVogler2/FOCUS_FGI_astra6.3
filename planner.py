"""Serial schedule generation with multiple fleet orders and hard verification."""

from collections import Counter, defaultdict
from fractions import Fraction
from heapq import heapify, heappop, heappush
from itertools import permutations

from model import Booking, Plan, admit, eligible, goal


def price(rule, late):
    return sum(
        rate * max(0, min(late, stop) - start)
        for (start, rate), (stop, _) in zip(rule.curve, (*rule.curve[1:], (late, 0)))
    )


def outcomes(c, ends):
    finish, costs = {}, {}
    for r in c.rows:
        if r.status != "in_scope":
            continue
        a = r.aircraft
        rule = c.rules.get(a)
        finish[a] = costs[a] = None
        if all(k in ends for k in r.open_jobs):
            finish[a] = max(ends[k] for k in r.open_jobs)
            if rule:
                finish[a] += rule.lag
                due = goal(r, c.zone, rule.clock)
                if due is not None:
                    costs[a] = price(rule, finish[a] - due)
    return finish, costs


def respects(j, start, times):
    for e in j.parents:
        lo, hi = times[e.parent]
        if len(e.kind) == 2:
            if (lo if e.kind[0] == "S" else hi) + e.lag > (
                start if e.kind[1] == "S" else start + j.minutes
            ):
                return False
        elif e.kind == "SAME" and start != lo:
            return False
        elif e.kind == "OVERLAP" and not lo <= start < hi:
            return False
        elif e.kind == "AFTER" and start < hi:
            return False
    return True


class Ledger:
    def __init__(self, roster):
        self.cap = {
            p: n * 85 // 100
            for p, n in Counter(x.pool for x in roster.values()).items()
        }
        self.used = Counter()
        self.last = {}
        self.heads = Counter()

    def begin(self, s):
        self.slot = s
        self.free = defaultdict(dict)
        for name, p in s.roster.items():
            self.free[p.pool][name] = p
        self.tools = s.tools.copy()
        for name, a in s.external:
            if name not in s.roster or not self.book(
                a, s.end - s.start, (s.roster[name].pool,), (name,), external=True
            ):
                raise ValueError("external duty")

    def book(
        self, a, duration, roles, fixed=(), external=False, requirements=(), team=None
    ):
        s = self.slot
        crew = {}
        new = Counter()
        if fixed and len(fixed) != len(roles):
            return
        for i, role in enumerate(roles):
            pool = self.free[role]
            for name in (fixed[i],) if fixed else pool:
                if name in crew or name not in pool:
                    continue
                p = pool[name]
                # A matching trade cannot stand in for a missing team assignment.
                # Anonymous legacy fixtures use the role as their only pool on both sides.
                if not external and (
                    p.team != team or (team is None) != (p.bemsid is None)
                ):
                    continue
                if not external and not (
                    p.valid_from <= s.start and s.start + duration <= p.valid_until
                ):
                    continue
                if requirements and any(
                    not any(
                        h.active
                        and h.name in alternatives
                        and h.start <= s.start
                        and s.start + duration <= h.end
                        for h in p.holdings
                    )
                    for alternatives in requirements
                ):
                    continue
                travel = 0
                if name in self.last:
                    old, slack = self.last[name]
                    if old != a:
                        if slack < 15:
                            continue
                        travel = 15
                elif self.heads[role] + new[role] >= self.cap[role]:
                    continue
                if self.used[name] + duration + travel > p.budget:
                    continue
                crew[name] = duration + travel
                new[role] += name not in self.last
                break
            else:
                return
        for name, minutes in crew.items():
            del self.free[s.roster[name].pool][name]
            self.used[name] += minutes
            self.last[name] = a, s.end - s.start - duration
        self.heads.update(new)
        return tuple(crew)


def decode(c, order):
    jobs = eligible(c)
    rank = {a: i for i, a in enumerate(order)}
    locks = {b.key: b for b in c.locks}
    deferred = c.inspections.deferred if c.inspections else ()
    estimates = c.inspections.estimates if c.inspections else ()
    held = {r.aircraft for r in c.rows if r.active_constraints}
    times = dict(c.completed)
    waiting, followers = {}, defaultdict(list)
    blocked, work, ready = {}, [], []
    # A lock's prerequisite cone takes priority over ordinary economic choices.
    urgent = set(locks)
    stack = list(urgent)
    while stack:
        k = stack.pop()
        if k not in jobs:
            raise ValueError("lock outside scope")
        for e in jobs[k].parents:
            if e.parent in jobs and e.parent not in urgent:
                urgent.add(e.parent)
                stack.append(e.parent)

    def push(k):
        heappush(
            ready,
            (
                locks[k].start
                if k in locks
                else float("inf")
                if k not in urgent
                else 10**15,
                rank[jobs[k].aircraft],
                k in estimates,
                k,
            ),
        )

    for k, j in jobs.items():
        if j.aircraft in held or j.hold:
            blocked[k] = "hold"
        elif j.requirements is None:
            blocked[k] = "unknown certification requirements"
        elif not c.receipts.issuperset(j.parts):
            blocked[k] = "parts"
        elif any(e.parent not in jobs and e.parent not in times for e in j.parents):
            blocked[k] = "external or missing predecessor"
        else:
            waiting[k] = sum(e.parent not in times for e in j.parents)
            for e in j.parents:
                followers[e.parent].append(k)
            if not waiting[k]:
                push(k)
    shift = None
    for s in c.slots:
        if shift != s.shift:
            ledger = Ledger(s.roster)
            shift = s.shift
        ledger.begin(s)
        retry = []
        failed = set()
        while ready:
            item = heappop(ready)
            k = item[-1]
            j = jobs[k]
            lock = locks.get(k)
            signature = (j.aircraft, j.minutes, j.roles, j.requirements, j.team)
            end = s.start + j.minutes
            if (
                (lock and lock.start != s.start)
                or (s.shift == c.slots[0].shift and k in deferred)
                or j.aircraft not in s.allowed
                or s.start < j.earliest
                or end > s.end
                or (j.latest is not None and end > j.latest)
                or (s.last_start is not None and s.start > s.last_start)
                or (j.tool and ledger.tools.get(j.tool, 0) < 1)
                or (not lock and signature in failed)
                or not respects(j, s.start, times)
            ):
                retry.append(item)
                continue
            crew = ledger.book(
                j.aircraft,
                j.minutes,
                j.roles,
                lock.crew if lock else (),
                requirements=j.requirements,
                team=j.team,
            )
            if not crew:
                if not lock:
                    failed.add(signature)
                retry.append(item)
                continue
            if j.tool:
                ledger.tools[j.tool] -= 1
            work.append(Booking(k, s.start, crew))
            times[k] = s.start, end
            for child in followers[k]:
                waiting[child] -= 1
                if not waiting[child]:
                    push(child)
        ready = retry
        heapify(ready)
    if not set(c.locks).issubset(work):
        raise ValueError("unmet protected commitment")
    for k in jobs.keys() - times.keys():
        blocked.setdefault(
            k,
            "unresolved dependency or cycle"
            if waiting.get(k)
            else "no placement within horizon",
        )
    return Plan(
        work,
        blocked,
        *outcomes(c, {k: v[1] for k, v in times.items()}),
        inspection_revision=c.inspections.revision if c.inspections else None,
    )


def solve(c, *, observe=None, experience=None):
    from verify import verify

    admit(c)
    rows = {r.aircraft: r for r in c.rows if r.status == "in_scope"}
    count = sorted(rows, key=lambda a: (len(rows[a].open_jobs), a))

    def density(a):
        rule = c.rules.get(a)
        effort = sum(
            c.jobs[k].minutes * len(c.jobs[k].roles) for k in rows[a].open_jobs
        )
        return (
            rule is None,
            -Fraction(max(rate for _, rate in rule.curve), effort) if rule else 0,
            a,
        )

    orders = [tuple(count), tuple(sorted(rows, key=density))]
    if len(rows) <= 5 and len(c.jobs) <= 40:
        orders.extend(permutations(count))
    best = None
    for order in dict.fromkeys(orders):
        try:
            trial = decode(c, order)
        except ValueError as exc:
            if str(exc) != "unmet protected commitment":
                raise
            continue
        verify(c, trial)
        if observe is not None:
            observe(order, trial)
        if best is None:
            best = trial
            continue

        def unknown(p):
            return {("penalty", a) for a, x in p.penalties.items() if x is None} | {
                ("finish", a) for a, x in p.finish.items() if x is None
            }

        def score(p):
            return sum(x for x in p.penalties.values() if x is not None), len(p.blocked)

        if unknown(trial) < unknown(best) or (
            unknown(trial) == unknown(best) and score(trial) < score(best)
        ):
            best = trial
    if best is None:
        raise ValueError("unmet protected commitment")
    if experience is not None:
        from experience import prefer_crews

        return prefer_crews(c, best, experience)
    return best
