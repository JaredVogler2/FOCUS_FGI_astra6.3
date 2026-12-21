"""Bounded global ordering for a common, finite-capacity trade.

An A* state identifies the set already released. Its elapsed capacity is
determined by that set alone. The lower bound uses exact integers and a
price prefix over the capacities of successive slots. For an aircraft which
needs d seats, its block cannot start before t consumed seats or at a count
that is not a subset sum of the other demands. Minimize the reduced cost of
the block over *every* remaining possible start, then sum. The prefix terms
cancel on adjacent blocks.

Only a bound for a relaxed problem. A sequence returned by this program is
a proposal for the forward hard decoder, never an executable schedule.
"""

from bisect import bisect_left
from dataclasses import dataclass
from functools import lru_cache
from heapq import heappop, heappush
from itertools import accumulate, repeat

from fleet_dispatch import remaining


def near(model, order, radius=5, *, offset=0, deadline=None):
    """Lowest compressed cost with each item displaced at most radius positions."""
    order = tuple(order)
    if not (0 <= radius <= 8 and offset >= 0 and sorted(order) == sorted(model.names)):
        raise ValueError("Invalid order window")
    positions = [model.names.index(a) for a in order]
    size = [model.demand[k] for k in positions]
    costs = [model.cost[k] for k in positions]
    n = len(order)
    full = (1 << n) - 1
    pred = {}
    visited = 0

    @lru_cache(None)
    def evaluate(mask, seats):
        nonlocal visited
        visited += 1
        if visited % 1024 == 1:
            remaining(deadline)
        if mask == full:
            return 0
        i = mask.bit_count()
        oldest = i - radius
        # If this item is unscheduled, it cannot be deferred again.
        if oldest >= 0 and not mask >> oldest & 1:
            options = 1 << oldest
        else:
            options = ((1 << min(n, i + radius + 1)) - 1) & ~mask
        best = None
        while options:
            bit = options & -options
            j = bit.bit_length() - 1
            end = seats + size[j]
            column = min(
                len(model.capacity) - 1, bisect_left(model.capacity, end) + offset
            )
            value = costs[j][column] + evaluate(mask | bit, end)
            if best is None or value < best:
                best = value
                pred[mask] = bit
            options -= bit
        return best

    cost = evaluate(0, 0)
    evaluate.cache_clear()
    mask = 0
    sequence = []
    while mask < full:
        bit = pred[mask]
        sequence.append(order[bit.bit_length() - 1])
        mask |= bit
    return tuple(sequence), cost + model.constant, visited


@dataclass(frozen=True)
class Ordering:
    order: tuple[str, ...]
    value: int
    bound: int
    status: str
    expanded: int
    discovered: int


def score(model, sequence):
    end = 0
    total = model.constant
    for key in sequence:
        j = model.names.index(key)
        end += model.demand[j]
        total += model.cost[j][bisect_left(model.capacity, end)]
    return total


def costs(model, scale, slopes, deadline):
    """Return per-aircraft cost and minimum reduced cost by start position."""
    widths = [b - a for a, b in zip((0,) + model.capacity, model.capacity)]
    if (
        type(scale) is not int
        or scale <= 0
        or len(slopes) != len(widths)
        or not all(type(x) is int for x in slopes)
        or not widths
        or min(widths) <= 0
        or model.capacity[-1] != sum(model.demand)
        or not model.demand
        or min(model.demand) < 1
        or model.constant < 0
        or any(v < 0 for row in model.cost for v in row)
    ):
        raise ValueError("Invalid prices or capacity")
    prefix = list(
        accumulate(
            (step for step, n in zip(slopes, widths) for _ in range(n)), initial=0
        )
    )
    raw, low = [], []
    for i, (d, rates) in enumerate(zip(model.demand, model.cost, strict=True)):
        remaining(deadline)
        possible = 1
        for j, k in enumerate(model.demand):
            if j != i:
                possible |= possible << k
        reachable = possible.to_bytes((possible.bit_length() + 7) // 8, "little")
        row = [v for v, n in zip(rates, widths, strict=True) for _ in repeat(None, n)][
            d - 1 :
        ]
        raw.append(row)
        best = [None] * len(row)
        current = None
        for t in reversed(range(len(row))):
            if reachable[t // 8] >> (t % 8) & 1:
                v = scale * row[t] + prefix[t] - prefix[t + d]
                if current is None or v < current:
                    current = v
            best[t] = current
        low.append(best)
    return prefix, raw, low


def global_order(model, initial, scale, slopes, *, budget=200_000, deadline=None):
    initial = tuple(initial)
    if (
        sorted(initial) != sorted(model.names)
        or len(set(initial)) != len(initial)
        or type(budget) is not int
        or budget < 0
    ):
        raise ValueError("Invalid sequence or search limit")
    prefix, raw, low = costs(model, scale, slopes, deadline)
    # A prefix for the same subset at lower cost dominates every other
    # permutation of that prefix. No path-dependent resource claim is made.
    limit = score(model, initial)
    incumbent = initial
    names = model.names
    sizes = model.demand
    all_items = (1 << len(names)) - 1
    seen = {0: model.constant}
    start_bound = model.constant + -(
        -(prefix[-1] + sum(row[0] for row in low)) // scale
    )
    # Negative dual estimates are valid but dominated by accrued cost.
    q = [(max(model.constant, start_bound), 0, 0, model.constant, ())]
    expanded = 0
    while q:
        bound, neg, mask, spent, seq = heappop(q)
        if spent != seen[mask]:
            continue
        if bound >= limit:
            break
        if expanded >= budget:
            return Ordering(incumbent, limit, bound, "LIMIT", expanded, len(seen))
        if expanded % 256 == 0:
            remaining(deadline)
        expanded += 1
        t = -neg
        candidates = all_items ^ mask
        while candidates:
            bit = candidates & -candidates
            candidates ^= bit
            j = bit.bit_length() - 1
            code = mask | bit
            paid = spent + raw[j][t]
            if paid >= seen.get(code, limit):
                continue
            tail = all_items ^ code
            if not tail:
                incumbent = seq + (names[j],)
                limit = paid
                continue
            next_t = t + sizes[j]
            h = prefix[-1] - prefix[next_t]
            while tail:
                b = tail & -tail
                tail ^= b
                h += low[b.bit_length() - 1][next_t]
            floor = paid + max(0, -(-h // scale))
            if floor >= limit:
                continue
            seen[code] = paid
            heappush(q, (floor, -next_t, code, paid, seq + (names[j],)))
    return Ordering(incumbent, limit, limit, "RELAXATION_OPTIMAL", expanded, len(seen))


SCALE = 1_000_000


def capacity_prices(model, *, rounds=120, step=12, deadline=None):
    """Estimate slot prices by repeated independent choices of the cheapest block.

    Start each slope at the change in total modeled cost per required seat.
    Increase the prices of underused slots, attracting more blocks to them.
    Smooth the occupancy signal over adjacent buckets and reduce the step
    size quadratically. All arithmetic is deterministic. Neither the step
    updates nor these endpoint samples assert feasibility or a lower bound.
    The ordering algorithm independently minimizes over reachable positions.
    """
    if type(rounds) is not int or rounds <= 0 or type(step) is not int or step <= 0:
        raise ValueError("Invalid capacity-price iteration")
    ends = (0,) + model.capacity
    widths = [b - a for a, b in zip(ends, ends[1:])]
    n = len(widths)
    groups = []
    totals = [0] * n
    for size, prices in zip(model.demand, model.cost, strict=True):
        options = []
        for i, (end, v) in enumerate(zip(model.capacity, prices, strict=True)):
            totals[i] += v
            if end >= size:
                k = bisect_left(ends, end - size, 1)
                # Slot k has cost-density slopes[k-1]. Portion of it within
                # the assigned block is the suffix after end-size.
                partial = ends[k] - (end - size)
                options.append(
                    (SCALE * v, i + 1, k, partial, partial * SCALE // widths[k - 1])
                )
        groups.append(options)
    slopes = [(v - totals[0]) * SCALE // ends[-1] for v in totals]
    height = max(1, slopes[-1])
    velocity = [0] * n
    best = None
    for iteration in range(rounds):
        remaining(deadline)
        prefix = list(accumulate((s * d for s, d in zip(slopes, widths)), initial=0))
        merit = prefix[-1]
        delta = [0] * (n + 1)
        for options in groups:
            amount, i, k, frac = min(
                (v - prefix[i] + prefix[k] - slopes[k - 1] * portion, i, k, frac)
                for v, i, k, portion, frac in options
            )
            merit += amount
            delta[k - 1] += frac
            delta[k] += SCALE - frac
            delta[i] -= SCALE
        if best is None or merit > best:
            best = merit
            solution = tuple(slopes)
        signal = [SCALE - u for u in accumulate(delta[:-1])]
        for _ in range(4):
            signal = [
                (left + 2 * mid + right) // 4
                for left, mid, right in zip(
                    [signal[0]] + signal[:-1], signal, signal[1:] + [signal[-1]]
                )
            ]
        eta = step * height * (rounds - iteration) ** 2 // (1000 * rounds**2)
        velocity = [3 * v // 4 + eta * x // SCALE for v, x in zip(velocity, signal)]
        slopes = [s + v for s, v in zip(slopes, velocity)]
    return solution


def ranking_model(model, buffer):
    """An offset can rank proposals but cannot certify the original problem."""
    from dataclasses import replace

    if type(buffer) is not int or buffer < 0:
        raise ValueError("Expected a nonnegative slot offset")
    if buffer == 0:
        return model
    return replace(
        model,
        cost=tuple(
            tuple(row[min(i + buffer, len(row) - 1)] for i in range(len(row)))
            for row in model.cost
        ),
    )


def guide(model, prefix, buffer, *, budget, deadline=None):
    """Propose an unrestricted order using only this cutoff's normalized case."""
    surrogate = ranking_model(model, buffer)
    seed, initial, _ = near(surrogate, prefix, deadline=deadline)
    slopes = capacity_prices(surrogate, deadline=deadline)
    ordering = global_order(
        surrogate, seed, SCALE, slopes, budget=budget, deadline=deadline
    )
    if (
        ordering.value != score(surrogate, ordering.order)
        or ordering.value > initial
        or ordering.bound > ordering.value
    ):
        raise ValueError("Inconsistent capacity order")
    return ordering


def compress(network, covered):
    """Select a busy trade by required seats relative to ordinary roster capacity."""
    from collections import Counter
    from fractions import Fraction
    from fleet_certificate import packing

    demand = Counter()
    for j in network.jobs.values():
        if j.aircraft in covered:
            demand.update(j.roles)
    if not demand:
        return None, None
    trade = max(
        sorted(demand),
        key=lambda r: Fraction(demand[r]) / Fraction(network.capacity.get(r, 1)),
    )
    return trade, packing(network.c, covered, trade)
