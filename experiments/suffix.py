"""Test the effect of final-slot requirements on a fully verified development replay.

These are separate offline probes. They do not replace or retime any lead list.
"""

import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
from time import perf_counter

from benchmark import restore
from fleet_certificate import packing
from fleet_cost import better, compare, known_subtotal, priced
from fleet_dispatch import Network
from fleet_global import SCALE, capacity_prices, global_order
from fleet_intake import read, require
from fleet_order_check import prove
from fleet_source import CAL, ZONE, SCENES
from fleet_suffix import regrid, tighten
from refresh import Store
from verify import verify
from workload import digest


def source(home, scene, *, before_crew=False):
    """Reconstruct four-method development output for an offline experiment.

    Pre-staffing screens recover the original, verified economic assignments
    so approved experience can have no effect on the next economic search.
    """
    settings = json.loads((home / "settings.json").read_bytes())
    require(settings["suite"] == "development", "Development fixtures only")
    sample = read(
        home / "source", Store(CAL, zone=ZONE), scene, settings["source"], "full"
    )
    root = home / scene / "capacity"
    receipt = json.loads((root / "cycle.json").read_bytes())
    raw = (root / "forecast.json").read_bytes()
    require(
        digest(raw) == receipt["forecast"]
        and receipt["inputs"]["normalized"] == sample.report["normalized"],
        "Mismatched forecast or physical input",
    )
    base = restore(raw)
    verify(sample.case, base)
    if before_crew:
        from audit_fleet import audit_seats

        details = (root / "crew.json").read_bytes()
        require(digest(details) == receipt["crew_id"], "Mismatched staffing source")
        base = audit_seats(
            sample.case,
            replace(base, crew_choices=json.loads(details)),
            sample.evidence,
            receipt,
        )
    return sample.case, base, receipt


def screen(home, scene, solve):
    c, base, row = source(home, scene)
    detail = next(x["details"] for x in row["trials"] if x["name"] == "order-0")
    original = detail["order"]
    tick = perf_counter()
    m = packing(c, priced(base))
    improved = tighten(c, priced(base))
    slopes = regrid(m, improved, capacity_prices(m))
    initial = tuple(a for a in original if a in m.names)
    result = global_order(improved, initial, SCALE, slopes, budget=30000)
    require(result.status == "RELAXATION_OPTIMAL", "Unproved development objective")
    states = prove(improved, result.order, result.value, SCALE, slopes)
    require(
        detail["covered_bound"] <= result.bound <= known_subtotal(base),
        "Contradictory bounds",
    )
    changes = []
    print(
        json.dumps(
            dict(
                scene=scene,
                phase="proof",
                basis=row["forecast"],
                total=base.total,
                subtotal=known_subtotal(base),
                plain=detail["covered_bound"],
                stronger=asdict(result),
                reverse_states=states,
                proof_s=round(perf_counter() - tick, 5),
            )
        ),
        flush=True,
    )
    if solve:
        n = Network(c)
        suffix = tuple(a for a in original if a not in m.names)
        current = base
        for conserve in (True, False):
            start = perf_counter()
            proposal = n.generate(
                result.order + suffix, mode="scarce", conserve=conserve
            )
            verify(c, proposal)
            change = compare(base, proposal)
            hit = better(current, proposal)
            if hit:
                current = proposal
            changes.append(
                dict(
                    conserve=conserve,
                    verdict=hit,
                    delta=asdict(change),
                    subtotal=known_subtotal(proposal),
                    total=proposal.total,
                    solve_s=round(perf_counter() - start, 5),
                )
            )
        print(
            json.dumps(dict(scene=scene, phase="physical", trials=changes)), flush=True
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--home", type=Path, default=Path("results/capacity-study/development")
    )
    parser.add_argument("--solve", action="store_true")
    parser.add_argument("scenes", nargs="+", choices=SCENES)
    args = parser.parse_args()
    for item in args.scenes:
        screen(args.home, item, args.solve)
