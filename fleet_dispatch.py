"""Economic ranking and resource-constrained dispatch. Rankings never certify savings.

Service estimates use the binding pool, tool and longest downstream path. A
shared predecessor inherits urgency from its dependents. Real costs come from
the finished, independently verified schedule, never from these estimates.
"""

from collections import Counter, defaultdict, deque
from dataclasses import replace
from functools import cached_property, lru_cache
from heapq import heapify, heappop, heappush
from statistics import median
from time import perf_counter

from fleet_oracle import candidate, forced
from fleet_ranks import reverse_targets
from model import Booking, eligible, goal
from planner import Ledger, price, respects


class SearchLimit(Exception):
    """Discard incomplete work and return to the verified incumbent."""


class MissedLock(Exception):
    """There is no candidate on this path."""


def remaining(deadline):
    if deadline is not None and perf_counter() >= deadline:
        raise SearchLimit


def earliest(j, times):
    # Ordered construction only. A true negative lag can also have a feasible
    # out-of-order placement. Small enumeration considers such placements.
    start = j.earliest
    for edge in j.parents:
        x, y = times[edge.parent]
        if len(edge.kind) == 2:
            when = (x if edge.kind[0] == "S" else y) + edge.lag
            start = max(start, when - (j.minutes if edge.kind[1] == "F" else 0))
        else:
            start = max(start, y if edge.kind == "AFTER" else x)
    return start


class Network:
    def __init__(self, c):
        self.c = c
        self.rows = {r.aircraft: r for r in c.rows if r.status == "in_scope"}
        self.jobs = jobs = eligible(c)
        self.locks = {b.key: b for b in c.locks}
        self.deferred = c.inspections.deferred if c.inspections else ()
        self.estimates = c.inspections.estimates if c.inspections else ()
        self.blocked = forced(c, jobs)
        self.followers = followers = defaultdict(list)
        self.wait = {}
        self.signature = {}
        self.capacity = Counter()
        self.due = {
            a: goal(r, c.zone, c.rules[a].clock) if a in c.rules else None
            for a, r in self.rows.items()
        }
        for k, j in jobs.items():
            if k in self.blocked:
                continue
            self.signature[k] = (
                j.aircraft,
                j.minutes,
                j.roles,
                j.requirements,
                j.team,
                j.tool,
                k if k in self.locks else None,
            )
            self.wait[k] = sum(e.parent in jobs for e in j.parents)
            for e in j.parents:
                if e.parent in jobs:
                    followers[e.parent].append(k)
        queue = deque(k for k, v in self.wait.items() if not v)
        count = self.wait.copy()
        self.topo = []
        while queue:
            k = queue.popleft()
            self.topo.append(k)
            for child in followers[k]:
                count[child] -= 1
                if count[child] == 0:
                    queue.append(child)
        # Unreachable cycles stay unplaced, and can never supply a predecessor.
        self.critical = {}
        self.mandatory = {k: b.start for k, b in self.locks.items()}
        self.latest = {}
        inf = self.inf = 10**18
        for k in reversed(self.topo):
            j = jobs[k]
            self.critical[k] = (
                max((self.critical.get(x, 0) for x in followers[k]), default=0) + 1
            )
            latest = j.latest if j.latest is not None else inf
            self.latest[k] = min(latest, self.latest.get(k, inf))
            for edge in j.parents:
                p = edge.parent
                if p in jobs:
                    if k in self.mandatory:
                        self.mandatory[p] = min(
                            self.mandatory.get(p, inf), self.mandatory[k]
                        )
                    if self.latest[k] < inf:
                        self.latest[p] = min(self.latest.get(p, inf), self.latest[k])
        self.step = (
            int(median([b.start - a.start for a, b in zip(c.slots, c.slots[1:])]))
            if len(c.slots) > 1
            else 1
        )
        self.service = self._service()
        self.uncertain = {a for a, due in self.due.items() if due is None}
        self.uncertain.update(jobs[k].aircraft for k in self.blocked)
        self.uncertain.update(jobs[k].aircraft for k, v in count.items() if v)
        self.start = c.slots[0].start if c.slots else c.cutoff

    def _service(self):
        # Fractional number of slots under typical simultaneous resource supply.
        c = self.c
        pools, tools = defaultdict(list), defaultdict(list)
        for s in c.slots:
            for role, n in Counter(x.pool for x in s.roster.values()).items():
                pools[role].append(n * 85 // 100)
            for tool, n in s.tools.items():
                tools[tool].append(n)
        self.capacity = {k: max(1, median(v)) for k, v in pools.items()}
        self.tools = {k: max(1, median(v)) for k, v in tools.items()}
        service = {}
        for a, row in self.rows.items():
            demand, fixtures = Counter(), Counter()
            depth = 1
            for k in row.open_jobs:
                if k in self.blocked:
                    continue
                job = self.jobs[k]
                demand.update(job.roles)
                if job.tool:
                    fixtures[job.tool] += 1
                depth = max(depth, self.critical.get(k, 1))
            amount = max(
                [depth]
                + [n / self.capacity.get(k, 1) for k, n in demand.items()]
                + [n / self.tools.get(k, 1) for k, n in fixtures.items()]
            )
            service[a] = max(1, round(amount * self.step))
        return service

    def estimate(self, a, elapsed):
        if a in self.uncertain:
            return None
        rule = self.c.rules[a]
        # Convert completion of a virtual turn to a physical end.
        finish = self.start + elapsed - self.step + self.last_duration[a] + rule.lag
        return price(rule, finish - self.due[a])

    @cached_property
    def last_duration(self):
        return {
            a: int(median([self.jobs[k].minutes for k in r.open_jobs]))
            for a, r in self.rows.items()
        }

    def dispatch_order(self):
        """Dynamic integrated cost of a representative delay per unit service."""
        pending = set(self.rows) - self.uncertain
        result = []
        elapsed = 0
        while pending:
            turn = int(median([self.service[a] for a in pending]))

            def priority(a):
                t = elapsed + self.service[a]
                cost = self.estimate(a, t + turn) - self.estimate(a, t)
                return (-cost / self.service[a], self.service[a], a)

            a = min(pending, key=priority)
            result.append(a)
            elapsed += self.service[a]
            pending.remove(a)
        return tuple(result + sorted(self.uncertain))

    def refine_order(self, order, *, width=9, deadline=None):
        """Subset DP on overlapping blocks of the ranking estimate only."""
        order = list(order)
        count = len(order) - len(self.uncertain)
        if not 2 <= width <= 14 or set(order[count:]) != self.uncertain:
            raise ValueError("Invalid ranking window")
        for reverse in (False, True):
            offsets = list(range(0, max(count - 1, 0), max(1, width // 2)))
            for i in reversed(offsets) if reverse else offsets:
                remaining(deadline)
                keys = order[i : min(count, i + width)]
                start = sum(self.service[k] for k in order[:i])
                full = (1 << len(keys)) - 1
                times = [start] * (full + 1)
                for mask in range(1, full + 1):
                    bit = mask & -mask
                    times[mask] = (
                        times[mask ^ bit] + self.service[keys[bit.bit_length() - 1]]
                    )

                @lru_cache(None)
                def best(mask):
                    if not mask:
                        return 0, ()
                    ans = None
                    left = mask
                    while left:
                        bit = left & -left
                        k = keys[bit.bit_length() - 1]
                        cost, seq = best(mask ^ bit)
                        pair = (cost + self.estimate(k, times[mask]), seq + (k,))
                        ans = pair if ans is None else min(ans, pair)
                        left ^= bit
                    return ans

                order[i : i + len(keys)] = best(full)[1]
                best.cache_clear()
        return tuple(order)

    def ranks(self, order, mode):
        if set(order) != set(self.rows) or len(order) != len(self.rows):
            raise ValueError("Missing aircraft in dispatch order")
        if mode not in ("critical", "flow", "serial", "scarce", "reverse", "overlap"):
            raise ValueError("Unknown priority")
        target = {}
        elapsed = 0
        for a in order:
            elapsed += self.service[a]
            target[a] = elapsed
        guides = (
            reverse_targets(self, order, all_roles=mode == "reverse")
            if mode in ("scarce", "reverse")
            else {}
        )
        rank = {}
        for k in reversed(self.topo):
            j = self.jobs[k]
            base = target[j.aircraft]
            if mode != "serial":
                for child in self.followers[k]:
                    if child in rank:
                        base = min(base, rank[child][3])
            urgency = (
                base - (self.critical[k] - 1) * self.step if mode == "flow" else base
            )
            # Hard pins first, then prerequisites of pins, then tighter windows.
            lock = self.locks.get(k)
            rank[k] = (
                lock.start if lock else self.inf,
                self.mandatory.get(k, self.inf),
                self.latest[k],
                base,
                urgency,
                0 if mode == "serial" else -self.critical[k],
                k in self.estimates,
                k,
            )
        if mode == "flow":
            rank = {k: (*p[:3], p[4], p[3], *p[5:]) for k, p in rank.items()}
        if mode == "overlap":
            rank = {
                k: (*p[:3], p[3] - 2 * (self.critical[k] - 1) * self.step, *p[3:])
                for k, p in rank.items()
            }
        if guides:
            rank = {k: (*p[:3], guides[k], *p[3:]) for k, p in rank.items()}
        return {k: i for i, k in enumerate(sorted(rank, key=rank.get))}

    def generate(self, order, *, mode="critical", conserve=False, deadline=None):
        """Batch interchangeable ready work. Retry a failed resource class next slot."""
        remaining(deadline)
        priority = self.ranks(order, mode)
        c = self.c
        times = dict(c.completed)
        wait = self.wait.copy()
        work = []
        releases = []
        groups = defaultdict(list)

        def enable(k):
            t = earliest(self.jobs[k], times)
            if k in self.locks:
                t = max(t, self.locks[k].start)
            if k in self.deferred and c.slots:
                t = max(t, second_shift)
            heappush(releases, (t, priority[k], k))

        second_shift = next(
            (s.start for s in c.slots if s.shift != c.slots[0].shift), self.inf
        )
        for k, n in wait.items():
            if n == 0:
                enable(k)
        shift = None
        for s in c.slots:
            remaining(deadline)
            if not groups and not releases:
                break
            if shift != s.shift:
                ledger = Ledger(s.roster)
                shift = s.shift
                if conserve:
                    # Preserve scarce multi-qualified workers for restricted tasks.
                    roster = dict(
                        sorted(s.roster.items(), key=lambda pair: len(pair[1].holdings))
                    )
            ledger.begin(replace(s, roster=roster) if conserve else s)
            ready = [g[0] for g in groups.values()]
            heapify(ready)
            exhausted = set()
            while ready or (releases and releases[0][0] <= s.start):
                while releases and releases[0][0] <= s.start:
                    _, rank, k = heappop(releases)
                    sig = self.signature[k]
                    group = groups[sig]
                    if sig not in exhausted and (not group or rank < group[0][0]):
                        heappush(ready, (rank, k))
                    heappush(group, (rank, k))
                if not ready:
                    break
                rank, k = heappop(ready)
                sig = self.signature[k]
                group = groups.get(sig)
                if sig in exhausted or not group or group[0][1] != k:
                    continue
                j = self.jobs[k]
                end = s.start + j.minutes
                lock = self.locks.get(k)
                if lock and lock.start != s.start:
                    raise MissedLock
                crew = None
                if (j.latest is not None and end > j.latest) or not respects(
                    j, s.start, times
                ):
                    # All lower bounds were enforced by enable. A missed overlap
                    # or a missed latest finish cannot become usable any later.
                    pass
                else:
                    if (
                        j.aircraft in s.allowed
                        and end <= s.end
                        and (s.last_start is None or s.start <= s.last_start)
                        and (not j.tool or ledger.tools.get(j.tool, 0) > 0)
                    ):
                        crew = ledger.book(
                            j.aircraft,
                            j.minutes,
                            j.roles,
                            lock.crew if lock else (),
                            requirements=j.requirements,
                            team=j.team,
                        )
                    if not crew:
                        if lock:
                            raise MissedLock
                        exhausted.add(sig)
                        continue
                heappop(group)
                if group:
                    heappush(ready, group[0])
                else:
                    del groups[sig]
                if crew:
                    if j.tool:
                        ledger.tools[j.tool] -= 1
                    work.append(Booking(k, s.start, crew))
                    times[k] = (s.start, end)
                    for child in self.followers[k]:
                        wait[child] -= 1
                        if not wait[child]:
                            enable(child)
        if not set(c.locks).issubset(work):
            raise MissedLock
        blocked = self.blocked.copy()
        for k in wait.keys() - times.keys():
            blocked[k] = (
                "unresolved dependency or cycle"
                if wait[k]
                else "no placement within horizon"
            )
        return candidate(c, work, blocked)
