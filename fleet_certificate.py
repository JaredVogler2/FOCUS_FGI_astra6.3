"""Check an offline fleet lower bound in integers. No LP solver is trusted here.

Order the priced aircraft by *release*, before any handoff lag. In this order
give each a block equal to its mandatory number of seats in a common trade.
The end position e cannot exceed the cumulative capacity by its release, even
when actual work is split or interleaved. The cost curve gives a lower bound
g[a,e]. For any integer prefix function H and scale Q > 0,

 Q g[a,e] >= H[e] - H[e-d[a]] + min_z(Q g[a,z] - H[z] + H[z-d[a]]).

Summing cancels every intermediate H. The checker tries every integer z from
the aircraft demand through total demand. Any prefix, including an adversarial
or rounded one, yields a valid bound. These are positions in a relaxation,
never a claim that the original work can run as a single continuous block.
"""

from collections import Counter
from dataclasses import dataclass
from itertools import accumulate, repeat

from fleet_bound import release_limits
from model import admit, eligible, goal


@dataclass(frozen=True)
class Packing:
    names: tuple[str, ...]
    demand: tuple[int, ...]
    capacity: tuple[int, ...]  # cumulative seat counts in chronological order
    cost: tuple[tuple[int, ...], ...]  # optimistic price by release bucket
    constant: int  # jobs on aircraft needing no seats in this trade


def packing(c, names, trade="work"):
    """Necessary conditions for any plan pricing exactly this covered set."""
    admit(c)
    rows = {r.aircraft: r for r in c.rows if r.status == "in_scope"}
    names = tuple(sorted(names))
    if not names or len(set(names)) != len(names) or not set(names) <= rows.keys():
        raise ValueError("Need a nonempty, unique subset of eligible aircraft")
    if any(
        a not in c.rules or goal(rows[a], c.zone, c.rules[a].clock) is None
        for a in names
    ):
        raise ValueError("Missing penalty terms")
    jobs = eligible(c)
    count = Counter()
    durations = set()
    for job in jobs.values():
        if job.aircraft in names and trade in job.roles:
            count[job.aircraft] += job.roles.count(trade)
            durations.add(job.minutes)
    required = sum(count.values())
    if not required:
        raise ValueError("No demand on this resource")
    shortest = min(durations)
    # A full-slot outside duty consumes an activation. It ends exactly at the
    # permitted transfer limit. Such a worker cannot switch to an eligible
    # aircraft later in the same shift, even across unused slots.
    taken = set()
    shift = None
    ends, cumulative = [], []
    available = 0
    for s in c.slots:
        if shift != s.shift:
            taken.clear()
            shift = s.shift
        external = {n for n, _ in s.external if s.roster[n].pool == trade}
        taken.update(n for n, a in s.external if a not in rows and n in external)
        if s.end - s.start < shortest:
            continue
        active = sum(p.pool == trade for p in s.roster.values()) * 85 // 100
        units = active - len(external | taken)
        if units > 0:
            available = min(required, available + units)
            ends.append(s.start + shortest)
            cumulative.append(available)
            if available == required:
                break
    if available != required:
        raise ValueError("This priced set exceeds optimistic capacity")
    earliest = release_limits(c, names)
    constant = 0
    costs = []
    for a in names:
        rule = c.rules[a]
        anchor = goal(rows[a], c.zone, rule.clock)

        def optimistic(t):
            late = max(0, max(t + rule.lag, earliest[a]) - anchor)
            # Integrate changes in marginal rate, including decreases.
            amount = prior = 0
            for threshold, rate in rule.curve:
                amount += (rate - prior) * max(0, late - threshold)
                prior = rate
            return amount

        if count[a]:
            costs.append(tuple(optimistic(t) for t in ends))
        else:
            constant += optimistic(c.cutoff)
    items = tuple(a for a in names if count[a])
    return Packing(
        items, tuple(count[a] for a in items), tuple(cumulative), tuple(costs), constant
    )


def certify(instance, scale, slopes):
    """Exhaustively reprice every possible compressed end using exact integers."""
    if (
        type(scale) is not int
        or scale <= 0
        or len(slopes) != len(instance.capacity)
        or any(type(x) is not int for x in slopes)
    ):
        raise ValueError("Need an integer step for each block and a positive scale")
    ends = instance.capacity
    widths = tuple(b - a for a, b in zip((0,) + ends, ends))
    if min(widths) <= 0 or ends[-1] != sum(instance.demand):
        raise ValueError("Invalid cumulative capacity")
    prefix = list(
        accumulate(
            (step for step, n in zip(slopes, widths) for _ in range(n)), initial=0
        )
    )
    total = scale * instance.constant + prefix[-1]
    for size, costs in zip(instance.demand, instance.cost, strict=True):
        prices = (
            x for n, v in zip(widths, costs, strict=True) for x in repeat(scale * v, n)
        )
        total += min(
            value - prefix[end] + prefix[end - size]
            for end, value in enumerate(prices, 1)
            if end >= size
        )
    # Every achievable synthetic penalty is integral. Round *the sum* up.
    return max(0, -(-total // scale))
