"""Independent backward proof for the offline common-trade relaxation.

The online ordering search builds prefixes. This checker instead fixes the
last aircraft, then the next-to-last, and so on. It neither imports that
search nor trusts a node count, queue ordering, or floating-point solver.
"""

from bisect import bisect_left


def prove(model, order, target, scale, slopes, *, max_states=500_000):
    """Return the number of distinct reverse states needed to certify target.

    A feasible order in the one-trade relaxation attains target. To rule out
    anything cheaper, bound the remaining prefix after fixing a suffix. This
    is a proof about seat demand only, never a full physical assignment.
    """
    if (
        type(scale) is not int
        or scale <= 0
        or type(target) is not int
        or target < 0
        or sorted(order) != sorted(model.names)
        or len(set(order)) != len(order)
        or len(slopes) != len(model.capacity)
        or any(type(x) is not int for x in slopes)
        or not model.demand
        or min(model.demand) < 1
        or sum(model.demand) != model.capacity[-1]
        or type(max_states) is not int
        or max_states < 1
    ):
        raise ValueError("Invalid ordering proof")
    # Reproduce the stated upper bound in the relaxed model independently.
    indices = {a: i for i, a in enumerate(model.names)}
    paid = model.constant
    count = 0
    for a in order:
        i = indices[a]
        count += model.demand[i]
        paid += model.cost[i][bisect_left(model.capacity, count)]
    if paid != target:
        raise ValueError("Order does not attain the declared value")
    # For every integer endpoint D, tabulate the cheapest reduced block
    # among all ends <= D. Do not assume a reachable start or use a
    # minimum from the online ordering search.
    H = [0]
    previous = 0
    for end, x in zip(model.capacity, slopes, strict=True):
        if end <= previous:
            raise ValueError("Capacity is not cumulative")
        origin = H[-1]
        H.extend(origin + x * k for k in range(1, end - previous + 1))
        previous = end
    least = []
    for demand, prices in zip(model.demand, model.cost, strict=True):
        row = [None] * demand
        best = None
        for stop, cost in zip(model.capacity, prices, strict=True):
            charged = scale * cost
            for e in range(len(row), stop + 1):
                v = charged + H[e - demand] - H[e]
                best = v if best is None or v < best else best
                row.append(best)
        least.append(row)

    # Last-position branching. A cheaper suffix dominates any more costly
    # suffix with precisely the same set. Revisit if a better one arrives.
    record = {}
    todo = [((1 << len(order)) - 1, count, model.constant)]
    while todo:
        left, end, spent = todo.pop()
        if not left:
            if spent < target:
                raise ValueError("A cheaper relaxed permutation exists")
            continue
        if left in record and record[left] <= spent:
            continue
        if len(record) >= max_states and left not in record:
            raise ValueError("Reverse proof incomplete")
        record[left] = spent
        options = []
        low = H[end]
        for i in range(len(order)):
            bit = 1 << i
            if left & bit:
                options.append((i, bit))
                low += least[i][end]
        # Any better integer solution would cost at most target - 1.
        if low > (target - 1 - spent) * scale:
            continue
        ix = bisect_left(model.capacity, end)
        for i, bit in options:
            todo.append((left ^ bit, end - model.demand[i], spent + model.cost[i][ix]))
    return len(record)
