"""Compare physical dispatch under optimistic and buffered ordering assumptions.

Development-only diagnostic. Every changed forecast is independently checked.
The shadow capacities guide ranking. Actual crew and tools remain unchanged.
"""

import argparse
from copy import copy
from dataclasses import asdict
import json
from pathlib import Path
from time import perf_counter
from benchmark import restore
from fleet_certificate import packing
from fleet_cost import better, compare, known_subtotal, priced
from fleet_dispatch import Network
from fleet_global import guide as rank
from fleet_intake import read, require
from fleet_source import CAL, ZONE
from refresh import Store
from verify import verify


def screen(home, scene):
    settings = json.loads((home / "settings.json").read_bytes())
    require(settings["suite"] == "development", "Use only development fixtures")
    c = read(
        home / "source", Store(CAL, zone=ZONE), scene, settings["source"], "full"
    ).case
    base = restore((home / scene / "search/forecast.json").read_bytes())
    verify(c, base)
    n = Network(c)
    original = n.refine_order(n.dispatch_order())
    m = packing(c, priced(base))
    prefix = tuple(a for a in original if a in m.names)
    tail = tuple(a for a in original if a not in m.names)

    def record(**event):
        print(json.dumps(dict(scene=scene, **event)), flush=True)

    orders = {"local": original}
    for offset in (0, 2, 4):
        t0 = perf_counter()
        result = rank(m, prefix, offset, budget=30_000)
        order = result.order + tail
        record(
            phase="rank",
            offset=offset,
            proof=asdict(result),
            rank_s=round(perf_counter() - t0, 5),
        )
        if order not in orders.values():
            orders[offset] = order
    incumbent = base
    for label, order in orders.items():
        for factor in (
            (7, 8, 12) if label == "local" else (10, 7, 8, 12) if label == 0 else (10,)
        ):
            guide = copy(n)
            guide.capacity = {
                k: max(1, int(v * factor / 10)) if v < max(n.capacity.values()) else v
                for k, v in n.capacity.items()
            }
            for conserve in (False, True) if factor == 10 else (False,):
                t = perf_counter()
                p = guide.generate(order, mode="scarce", conserve=conserve)
                verify(c, p)
                change = compare(base, p)
                accepted = better(incumbent, p)
                if accepted:
                    incumbent = p
                record(
                    phase="verify",
                    choice=label,
                    factor=factor,
                    conserve=conserve,
                    accepted=accepted,
                    subtotal=known_subtotal(p),
                    total=p.total,
                    change=asdict(change),
                    seconds=round(perf_counter() - t, 5),
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenes", nargs="+")
    parser.add_argument("--home", type=Path, default=Path("results/fleet-dev"))
    args = parser.parse_args()
    for scene in args.scenes:
        screen(args.home, scene)
