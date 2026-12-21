"""Post-selection development study, outside the published policy and timings.

Test a different bottleneck order and a different set of resource targets.
The permutation dynamic program is exact only within its displacement limit on
the compressed single-resource problem. Every proposal has to survive a fresh
forward decode, independent hard audit, coverage comparison and fleet reprice.
"""

from bisect import bisect_left
from copy import copy
from functools import lru_cache
from pathlib import Path
from time import perf_counter
import argparse
import json

from benchmark import restore
from fleet_certificate import packing
from fleet_cost import better, compare, known_subtotal, priced
from fleet_dispatch import Network, remaining
from fleet_intake import read, require
from fleet_source import CAL, ZONE
from refresh import Store
from verify import verify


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


def target_network(n, model, order, lead):
    """Use capacity-derived target slots rather than independent estimated durations."""
    variant = copy(n)
    variant.service = n.service.copy()
    load = dict(zip(model.names, model.demand))
    consumed = 0
    last = 0
    for a in order:
        consumed += load[a]
        target = 1 + bisect_left(model.capacity, consumed)
        # Lead changes the virtual completion target, never a hard release.
        end = max(last + 1, (target + lead) * n.step)
        variant.service[a] = end - last
        last = end
    return variant


def proposals(c, base, order, *, radius=5, deadline=None):
    original = base
    verify(c, original)
    n = Network(c)
    model = packing(c, priced(original))
    prefix = tuple(a for a in order if a in model.names)
    tail = tuple(a for a in order if a not in model.names)
    trials = []
    sequences = [("prior", prefix)]
    for delta in (0, 2):
        start = perf_counter()
        sequence, estimate, nodes = near(
            model, prefix, radius, offset=delta, deadline=deadline
        )
        trials.append(
            dict(
                phase="rank",
                offset=delta,
                order=sequence,
                relaxed=estimate,
                visits=nodes,
                seconds=round(perf_counter() - start, 4),
            )
        )
        if all(sequence != old for _, old in sequences):
            sequences.append((f"near+{delta}", sequence))
    for label, sequence in sequences:
        for lead in (None, 0, -1):
            if label == "prior" and lead is None:
                continue
            remaining(deadline)
            t = perf_counter()
            guide = n if lead is None else target_network(n, model, sequence, lead)
            p = guide.generate(
                sequence + tail, mode="scarce", conserve=True, deadline=deadline
            )
            verify(c, p)
            diff = compare(original, p)
            accepted = better(base, p)
            if accepted:
                base = p
            trials.append(
                dict(
                    phase="verify",
                    order=label,
                    lead=lead,
                    seconds=round(perf_counter() - t, 4),
                    accepted=accepted,
                    total=p.total,
                    subtotal=known_subtotal(p),
                    comparable=diff.comparable,
                    full_change=diff.total_change,
                    covered_change=diff.covered_change,
                    newly_blocked=diff.newly_blocked,
                )
            )
    return base, trials


def screen(home, scene, radius):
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
    order = next(
        x["details"]["order"]
        for x in receipt["trials"]
        if x["name"] == receipt["selected"]
    )
    started = perf_counter()
    p, trials = proposals(data.case, base, order, radius=radius)
    print(
        json.dumps(
            dict(
                scene=scene,
                radius=radius,
                start=known_subtotal(base),
                covered=sorted(priced(p)),
                total=p.total,
                subtotal=known_subtotal(p),
                seconds=round(perf_counter() - started, 4),
                trials=trials,
            )
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenes", nargs="+")
    parser.add_argument("--home", type=Path, default=Path("results/fleet-dev"))
    parser.add_argument("--radius", type=int, default=5)
    args = parser.parse_args()
    for scene in args.scenes:
        screen(args.home, scene, args.radius)
