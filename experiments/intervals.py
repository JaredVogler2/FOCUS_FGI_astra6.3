"""Replay three development windows used to investigate slow price exclusions."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from experiments.suffix import source
from fleet_cost import compare
from fleet_neighborhood import Neighborhood
from fleet_oracle import candidate
from verify import verify


def diagnose(home, *, profiles=True):
    c, p, row = source(home, "busy")
    for lo, hi in ((307, 337), (62, 90), (338, 368)):
        n = Neighborhood(c, p, profiles=profiles)
        changed, receipt = n.solve(lo, hi, 1, deadline=None, nodes=5000, seconds=20)
        scheduled = candidate(c, (n.booked | changed).values(), p.blocked)
        verify(c, scheduled)
        if compare(p, scheduled).covered_change != -receipt.improvement:
            raise ValueError("Unreconciled change in development window")
        yield asdict(receipt) | dict(forecast=row["forecast"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--home", type=Path, default=Path("results/capacity-study/development")
    )
    cli.add_argument("--no-profiles", action="store_true")
    filters = cli.add_mutually_exclusive_group()
    filters.add_argument("--tight", action="store_true")
    filters.add_argument("--domains", action="store_true")
    args = cli.parse_args()
    from contextlib import nullcontext
    from unittest.mock import patch
    from experiments.propagation import Tight, Envelope

    method = Envelope if args.domains else Tight if args.tight else None
    with patch("fleet_deadlines.Limits", method) if method else nullcontext():
        for x in diagnose(args.home, profiles=not args.no_profiles):
            print(json.dumps(x, sort_keys=True), flush=True)
