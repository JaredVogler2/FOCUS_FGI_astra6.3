"""Global ordering diagnostic for a common, finite-capacity trade.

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

import argparse
from bisect import bisect_left
from dataclasses import asdict, dataclass
from heapq import heappop, heappush
from itertools import accumulate, repeat
import json
from pathlib import Path
from time import perf_counter

from benchmark import restore
from experiments.packing_order import near
from fleet_certificate import packing
from fleet_cost import better, compare, known_subtotal, priced
from fleet_dispatch import Network, remaining
from fleet_intake import read, require
from fleet_source import CAL, ZONE
from refresh import Store
from verify import verify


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


def screen(home, scene, budget, solve):
    settings = json.loads((home / "settings.json").read_bytes())
    require(settings["suite"] == "development", "Development fixtures only")
    data = read(
        home / "source", Store(CAL, zone=ZONE), scene, settings["source"], "full"
    )
    root = home / scene / "search"
    receipt = json.loads((root / "cycle.json").read_bytes())
    require(
        data.report["normalized"] == receipt["inputs"]["normalized"], "Wrong cutoff"
    )
    base = restore((root / "forecast.json").read_bytes())
    verify(data.case, base)
    order = next(
        x["details"]["order"]
        for x in receipt["trials"]
        if x["name"] == receipt["selected"]
    )
    model = packing(data.case, priced(base))
    certificates = json.loads(
        Path("evidence/fleet-prices-development.json").read_bytes()
    )
    witness = next(row for row in certificates["items"] if row["scene"] == scene)
    require(witness["normalized"] == data.report["normalized"], "Wrong source")
    costs_in = witness["certificate"]
    prefix = tuple(a for a in order if a in model.names)
    suffix = tuple(a for a in order if a not in model.names)
    start = perf_counter()
    warm, value, _ = near(model, prefix)
    opt = global_order(
        model, warm, costs_in["scale"], costs_in["slopes"], budget=budget
    )
    require(opt.value == score(model, opt.order), "Inconsistent relaxation")
    report = dict(
        scene=scene,
        initial=score(model, prefix),
        warm=value,
        base=known_subtotal(base),
        result=asdict(opt),
        rank_s=round(perf_counter() - start, 4),
        trials=[],
    )
    if solve:
        n = Network(data.case)
        incumbent = base
        for conserve in (True, False):
            t0 = perf_counter()
            p = n.generate(opt.order + suffix, mode="scarce", conserve=conserve)
            verify(data.case, p)
            delta = compare(base, p)
            accepted = better(incumbent, p)
            if accepted:
                incumbent = p
            report["trials"].append(
                dict(
                    conserve=conserve,
                    seconds=round(perf_counter() - t0, 5),
                    accepted=accepted,
                    total=p.total,
                    subtotal=known_subtotal(p),
                    change=asdict(delta),
                )
            )
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scenes", nargs="+")
    cli.add_argument("--home", type=Path, default=Path("results/fleet-dev"))
    cli.add_argument("--budget", type=int, default=200_000)
    cli.add_argument("--solve", action="store_true")
    args = cli.parse_args()
    for scene in args.scenes:
        screen(args.home, scene, args.budget, args.solve)
