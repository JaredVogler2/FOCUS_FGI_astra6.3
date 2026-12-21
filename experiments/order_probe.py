"""Post-hoc development screen. Re-rank the scarce bottleneck after decoding."""

import json
from pathlib import Path
from time import perf_counter

from benchmark import restore
from fleet_cost import compare, better, known_subtotal
from fleet_dispatch import Network
from fleet_search import exchange_order
from fleet_source import CAL, ZONE
from fleet_intake import read
from refresh import Store
from verify import verify


def screen(home, scene):
    doc = json.loads((home / "settings.json").read_bytes())
    if doc["suite"] != "development":
        raise ValueError("Development only")
    sample = read(home / "source", Store(CAL, zone=ZONE), scene, doc["source"], "full")
    case = sample.case
    n = Network(case)
    root = home / scene / "search"
    row = json.loads((root / "cycle.json").read_bytes())
    best = restore((root / "forecast.json").read_bytes())
    verify(case, best)
    original = best
    conserve = row["selected"] == "scarce"
    tried = set()
    for i in range(5):
        start = perf_counter()
        order = exchange_order(n, best, i)
        if order in tried:
            continue
        tried.add(order)
        p = n.generate(order, mode="scarce", conserve=conserve)
        verify(case, p)
        accepted = better(best, p)
        print(
            json.dumps(
                dict(
                    scene=scene,
                    round=i,
                    order=order,
                    verified=True,
                    subtotal=known_subtotal(p),
                    coverage=sorted(a for a, t in p.penalties.items() if t is not None),
                    delta=compare(best, p).covered_change,
                    net=compare(original, p).total_change,
                    accepted=accepted,
                    seconds=round(perf_counter() - start, 4),
                )
            ),
            flush=True,
        )
        if accepted:
            best = p


if __name__ == "__main__":
    for scene in ("initial", "busy", "removal"):
        screen(Path("results/fleet-dev"), scene)
