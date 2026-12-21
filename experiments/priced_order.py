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
from dataclasses import asdict
import json
from pathlib import Path
from time import perf_counter

from benchmark import restore
from fleet_global import near, score, global_order
from fleet_certificate import packing
from fleet_cost import better, compare, known_subtotal, priced
from fleet_dispatch import Network
from fleet_intake import read, require
from fleet_source import CAL, ZONE
from refresh import Store
from verify import verify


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
