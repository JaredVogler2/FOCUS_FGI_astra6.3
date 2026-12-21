"""Screen exact time slices of the measured development schedule only."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from experiments.suffix import source
from fleet_cost import compare, known_subtotal
from fleet_neighborhood import improve
from fleet_source import SCENES
from verify import verify


def screen(home, scene, **settings):
    c, base, row = source(home, scene)
    result = improve(c, base, **settings)
    verify(c, result.plan)
    return dict(
        scene=scene,
        policy=settings,
        starting_forecast=row["forecast"],
        before=known_subtotal(base),
        after=known_subtotal(result.plan),
        total=result.plan.total,
        change=asdict(compare(base, result.plan)),
        status=result.status,
        seconds=result.seconds,
        slices=[asdict(r) for r in result.slices],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenes", nargs="+", choices=SCENES)
    parser.add_argument(
        "--home", type=Path, default=Path("results/capacity-study/development")
    )
    parser.add_argument("--width", type=int, default=16)
    parser.add_argument("--radius", type=int, default=1)
    parser.add_argument("--group", type=int, default=1)
    parser.add_argument("--after", type=int, default=1)
    parser.add_argument("--seconds", type=float, default=10)
    parser.add_argument("--nodes", type=int, default=5000)
    parser.add_argument("--no-profiles", dest="profiles", action="store_false")
    args = vars(parser.parse_args())
    scenes = args.pop("scenes")
    for item in scenes:
        print(json.dumps(screen(scene=item, **args), sort_keys=True), flush=True)
