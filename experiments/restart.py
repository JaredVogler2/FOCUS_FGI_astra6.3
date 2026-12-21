"""Check whether a different verified starting order pays for another search.

Only use older development receipts. Reconstruct the candidate from its
stored dispatch order and original facts, then require the same priced and
forecast identities as the incumbent and the same historical objective.
No economic claim is made from a different blocked or priced census.
"""

import argparse
from dataclasses import asdict
from itertools import permutations
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from experiments.propagation import Tight
from experiments.suffix import source
from fleet_cost import compare, known_subtotal
from fleet_dispatch import Network
from fleet_search import SearchPolicy, refine
from fleet_source import SCENES
from planner import price
from verify import verify


def reassignment(c, base, trial, due):
    """Price every permutation of the small interchangeable groups."""
    result = []
    for group in trial["details"]["groups"]:
        if len(group) > 8:
            raise ValueError("Group outside development test")
        baseline = sum(base.penalties[a] for a in group)
        charges = {
            (a, b): price(
                c.rules[a], base.finish[b] - c.rules[b].lag + c.rules[a].lag - due[a]
            )
            for a in group
            for b in group
        }
        if any(charges[a, a] != base.penalties[a] for a in group):
            raise ValueError("Reference tariff differs from saved price")
        minimum = min(
            sum(charges[a, b] for a, b in zip(group, p, strict=True))
            for p in permutations(group)
        )
        result.append(dict(group=group, before=baseline, best=minimum))
    return result


def alternate(home, scene, count):
    c, base, row = source(home, scene, before_crew=True)
    n = Network(c)
    starters = sorted(
        (
            t
            for t in row["trials"]
            if t["name"] != row["selected"]
            and t["details"].get("mode") == "scarce"
            and t["subtotal"] is not None
            and not t["details"]["conserve"]
        ),
        key=lambda t: (t["subtotal"], t["name"]),
    )
    groups = next(t for t in row["trials"] if t["name"] == "assignment")
    attempts = [None, *starters[:count]]
    policy = SearchPolicy(close_passes=3, close_width=30)
    for i, trial in enumerate(attempts):
        tick = perf_counter()
        if trial:
            d = trial["details"]
            p = n.generate(tuple(d["order"]), mode=d["mode"], conserve=d["conserve"])
            verify(c, p)
            diff = compare(base, p)
            if not (
                diff.comparable
                and not diff.newly_blocked
                and p.total == trial["total"]
                and known_subtotal(p) == trial["subtotal"]
            ):
                raise ValueError("Altered historical candidate or coverage")
        else:
            p = base
        build = perf_counter() - tick
        answer, info = refine(c, p, policy, deadline=None)
        verify(c, answer)
        diff = compare(base, answer)
        if not diff.comparable or diff.newly_blocked:
            raise ValueError("Different coverage on restart")
        yield dict(
            scene=scene,
            index=i,
            starting=row["selected"] if trial is None else trial["name"],
            source=row["forecast"],
            status=info["status"],
            prior=known_subtotal(p),
            control=known_subtotal(base),
            final=known_subtotal(answer),
            total=answer.total,
            delta=asdict(diff),
            passes=[
                dict(
                    subtotal=step["subtotal"],
                    total=step["total"],
                    moved=step["moved"],
                    reassigned=step["same_time_reassigned"],
                )
                for step in info.get("passes", [])
            ],
            slowest=max(x["seconds"] for x in info["slices"]),
            seconds=round(perf_counter() - tick, 5),
            regenerate_s=round(build, 5),
            permutations=reassignment(c, answer, groups, n.due),
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--home", type=Path, default=Path("results/capacity-study/development")
    )
    cli.add_argument("--count", type=int, choices=(1, 2), default=2)
    cli.add_argument("scenes", nargs="+", choices=SCENES)
    args = cli.parse_args()
    with patch("fleet_deadlines.Limits", Tight):
        for label in args.scenes:
            for trial in alternate(args.home, label, args.count):
                print(json.dumps(trial, sort_keys=True), flush=True)
