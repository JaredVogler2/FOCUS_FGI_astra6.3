"""Development-only diagnostics for ranking policies without display timing."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fleet_crew import prefer, metrics, CrewPolicy
from fleet_intake import read
from fleet_source import CAL, ZONE, SCENES, capture
from fleet_search import SearchPolicy, optimize
from refresh import Store


def study(size, scenes, rounds):
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "source"
        checksum = capture(root, size, "development")
        store = Store(CAL, zone=ZONE)
        for scene in scenes:
            if scene == "fallback":
                store.seals["A26"] = "invalid"
            if scene == "recovery":
                store = Store(CAL, zone=ZONE)
            sample = read(root, store, scene, checksum)
            policy = SearchPolicy(perturbations=rounds)
            solution = optimize(sample.case, policy=policy)
            plan = prefer(
                sample.case,
                solution.plan,
                sample.evidence,
                CrewPolicy(150, frozenset({"specialist", "work"})),
            )
            yield dict(
                scene=scene,
                source=sample.report["normalized"],
                size=size,
                policy=asdict(policy),
                selected=solution.selected,
                crew=metrics(plan),
                trials=[
                    dict(
                        name=t.name,
                        total=t.total,
                        covered=t.subtotal,
                        decision=t.decision,
                        priced=len(t.covered),
                        blocked=t.blocked,
                        seconds=t.seconds,
                    )
                    for t in solution.trials
                ],
            )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--size", type=int, default=9000)
    cli.add_argument("--rounds", type=int, default=2)
    cli.add_argument("--scenes", nargs="+", choices=SCENES, default=SCENES)
    args = cli.parse_args()
    for row in study(args.size, args.scenes, args.rounds):
        print(json.dumps(row, sort_keys=True), flush=True)
