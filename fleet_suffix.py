"""A stronger offline order relaxation using a bound on the last few slots.

Work seats in a completed prefix must fit the cumulative work calendar.
If the last aircraft cannot fill its final slots, an earlier aircraft must
have work in them too. That forces a later and possibly costlier completion
of the preceding aircraft in release order. Charge only the part of that
cost above its own separated-release allowance. See FLEET_SEARCH.md.
"""

from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from itertools import accumulate

from fleet_bound import release_limits
from fleet_certificate import Packing, packing
from model import eligible, goal


def strands(jobs):
    """Partition into paths of strict, same-aircraft, different-slot edges.

    Keep at most one incoming and one outgoing edge per operation. Ignoring
    other constraints can only enlarge the set of schedules in this argument.
    """
    prev, after = {}, set()
    for k in sorted(jobs):
        for e in jobs[k].parents:
            if (
                (e.kind == "AFTER" or e.kind == "FS" and e.lag >= 0)
                and e.parent in jobs
                and e.parent not in after
            ):
                prev[k] = e.parent
                after.add(e.parent)
                break
    count = 0
    for k in sorted(jobs.keys() - after):
        path = []
        while k is not None:
            count += 1
            path.append(jobs[k])
            k = prev.get(k)
        yield path
    if count != len(jobs):
        raise ValueError("Strict cycle has no priced completion")


def room(jobs, trade, maxima, width):
    """Upper limits on trade seats possible in the final w slots of this aircraft.

    For a job h steps before a path endpoint, processing it in the last w
    slots puts that endpoint in the final w-h slots. If its duration exceeds
    the release minute in the last slot, subtract another slot. Bound how many
    such distinct endpoints fit using their required pool. Take the largest
    seat counts for that many jobs. Overcounting across groups is deliberate.
    """
    groups = defaultdict(list)
    for chain in strands(jobs):
        final = chain[0]
        for h, j in enumerate(chain[:width]):
            if trade in j.roles:
                groups[final.roles[0], final.minutes, h].append(j.roles.count(trade))
    result = {}
    for minutes in sorted({j.minutes for j in jobs.values()}):
        seats = [0] * (width + 1)
        for (role, duration, h), values in groups.items():
            most = tuple(accumulate(sorted(values, reverse=True), initial=0))
            for w in range(1 + h + (duration > minutes), width + 1):
                n = (w - h - (duration > minutes)) * maxima.get(role, 0)
                seats[w] += most[min(n, len(values))]
        result[minutes] = tuple(seats)
    return result


@dataclass(frozen=True)
class Window:
    slot: int
    price: int
    # The position thresholds at which earlier work is needed in
    # the final one, two, ... slots. Index zero is cumulative capacity.
    limits: tuple[int, ...]
    separated: int


@dataclass(frozen=True)
class Envelope:
    events: tuple[Window, ...]
    peaks: tuple[int, ...]
    costs: tuple[int, ...]
    calendar: tuple[int, ...]
    earlier: tuple[int, ...]

    def allowance(self, position):
        # If every release needs an earlier aircraft in its last slots,
        # cap this accounting allowance at the last possible price.
        i = bisect_left(self.peaks, position)
        return self.costs[min(i, len(self.costs) - 1)]


def calendar(case, trade, shortest):
    """Activation and external bookings, ignoring other capacity losses."""
    fleet = {r.aircraft for r in case.rows if r.status == "in_scope"}
    maxima = Counter()
    cumulative = [0]
    unavailable = set()
    shift = None
    for slot in case.slots:
        if slot.shift != shift:
            shift = slot.shift
            unavailable.clear()
        counts = Counter(p.pool for p in slot.roster.values())
        for role, n in counts.items():
            maxima[role] = max(maxima[role], n * 85 // 100)
        external = {n for n, _ in slot.external if slot.roster[n].pool == trade}
        unavailable.update(
            n for n, a in slot.external if a not in fleet and n in external
        )
        seats = max(0, counts[trade] * 85 // 100 - len(unavailable | external))
        cumulative.append(
            cumulative[-1] + (seats if slot.end - slot.start >= shortest else 0)
        )
    return maxima, cumulative


def envelope(case, a, jobs, trade, demand, earliest, shortest, maxima, capacity, width):
    rule = case.rules[a]
    row = next(r for r in case.rows if r.aircraft == a)
    anchor = goal(row, case.zone, rule.clock)

    def fee(end):
        late = max(0, max(end + rule.lag, earliest) - anchor)
        amount = prior = 0
        for threshold, rate in rule.curve:
            amount += (rate - prior) * max(0, late - threshold)
            prior = rate
        return amount

    tail = room(jobs, trade, maxima, width)
    events = []
    earlier = []
    for t, slot in enumerate(case.slots, 1):
        earlier.append(fee(slot.start + shortest))
        if capacity[t] < demand:
            continue
        for minutes, seats in tail.items():
            end = slot.start + minutes
            if end > slot.end or end + rule.lag < earliest:
                continue
            now = capacity[t if minutes >= shortest else t - 1]
            limits = (now,) + tuple(
                capacity[t - w] + seats[w] for w in range(1, min(width, t) + 1)
            )
            separated = min(limits)
            # Even with the entire earlier calendar available for this
            # aircraft, it must fit before its own chosen release.
            if separated >= demand:
                events.append(Window(t, fee(end), limits, separated))
    if not events:
        raise ValueError("No relaxed release for a priced aircraft")
    return Envelope(
        tuple(events),
        tuple(accumulate((x.separated for x in events), max)),
        tuple(x.price for x in events),
        tuple(x.limits[0] for x in events),
        tuple(earlier),
    )


def tighten(case, names, trade="work", *, width=10):
    """Return an additive ordering relaxation. Uses only physical inputs.

    Any feasible fleet with these priced names has cost at least the value
    of its own release permutation in the returned model. A lower bound
    requires minimization (or a valid bound) over *all* permutations.
    """
    if type(width) is not int or not 1 <= width <= 32:
        raise ValueError("Invalid final-slot window")
    base = packing(case, names, trade)
    demand = dict(zip(base.names, base.demand, strict=True))
    group = {a: {} for a in base.names}
    for key, j in eligible(case).items():
        if j.aircraft in group:
            group[j.aircraft][key] = j
    shortest = min(
        j.minutes for jobs in group.values() for j in jobs.values() if trade in j.roles
    )
    maxima, capacity = calendar(case, trade, shortest)
    earliest = release_limits(case, base.names)
    envelopes = {
        a: envelope(
            case,
            a,
            group[a],
            trade,
            demand[a],
            earliest[a],
            shortest,
            maxima,
            capacity,
            width,
        )
        for a in base.names
    }
    end = sum(base.demand)

    @lru_cache(maxsize=100_000)
    def previous(position, slot):
        # This lower bound can use even a duplicate aircraft as a
        # predecessor. Its identity is immaterial once we take a minimum.
        return min(
            (
                max(0, r.earlier[slot - 1] - r.allowance(position))
                for b, r in envelopes.items()
                if demand[b] <= position
            ),
            default=None,
        )

    # At fixed endpoints L..U, any possible release for L is a relaxation
    # of one for U. Use U for the earlier aircraft's allowance, which
    # increases with its position. This keeps the number of intervals small.
    rows = []
    knots = set(base.capacity)
    for a in base.names:
        size = demand[a]
        r = envelopes[a]
        ends = sorted({*base.capacity, size, *[v for v in r.peaks if size <= v < end]})
        values = []
        low = 1
        for high in ends:
            at = max(low, size)
            best = r.allowance(at)
            if high >= size and high > size:
                for idx in range(bisect_left(r.calendar, at), len(r.events)):
                    event = r.events[idx]
                    if event.price >= best:
                        break
                    # Below the allowance, at least one of the final
                    # windows cannot be filled by this aircraft alone.
                    w = next((w for w, v in enumerate(event.limits) if at > v), None)
                    if w is None:
                        raise ValueError("Inconsistent release allowance")
                    if w == 0:
                        continue
                    charge = previous(high - size, event.slot - w + 1)
                    if charge is not None:
                        best = min(best, event.price + charge)
            values.append(best)
            low = high + 1
        rows.append((ends, values))
        knots.update(ends)
    previous.cache_clear()
    limits = tuple(sorted(knots))
    costs = tuple(tuple(v[bisect_left(e, k)] for k in limits) for e, v in rows)
    return Packing(base.names, base.demand, limits, costs, base.constant)


def regrid(base, model, slopes):
    """Subdivide the already checked price intervals without changing H."""
    if not (
        model.names == base.names
        and model.demand == base.demand
        and set(base.capacity) <= set(model.capacity)
        and len(slopes) == len(base.capacity)
    ):
        raise ValueError("Unrelated price intervals")
    return tuple(slopes[bisect_left(base.capacity, k)] for k in model.capacity)
