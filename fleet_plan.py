"""Use the measured fleet policy on normalized cases or one synthetic shift."""

import argparse
from copy import deepcopy
from dataclasses import dataclass
import json
from pathlib import Path
from time import perf_counter

from fleet_bound import Bound, lower_bound
from fleet_crew import prefer
from fleet_cycle import CREW, CYCLE_BUDGET, POLICY, run_cycle, verify_development
from fleet_intake import require
from fleet_release import ROOT, load_decision
from fleet_search import Solution, optimize
from fleet_source import CAL, SCENES, SIZES, SUITES, ZONE, capture
from model import Plan
from refresh import Store
from verify import verify
from workload import encode


@dataclass(frozen=True)
class Recommendation:
    method: str
    economic: Solution
    staffed: Plan
    verified_opportunities: int
    bound: Bound


def recommend(case, evidence, crew_policy, *, deadline=None, on_verified=None):
    """Return the verified forecast for an already normalized, admitted case.

    A forecast has no dispatch authority. Pass a monotonic deadline for the
    economic stage, leaving time for crew verification and publication. An
    observer receives only independently verified economic incumbents.
    """
    verdict, _ = load_decision(ROOT)
    method = verdict["selected"]

    def observe(name, plan):
        # A subscriber may keep or annotate its own copy, even during a timeout.
        on_verified(name, deepcopy(plan))

    economic = optimize(
        case,
        method,
        policy=POLICY,
        deadline=deadline,
        on_verified=observe if on_verified is not None else None,
    )
    staffed = prefer(case, economic.plan, evidence, crew_policy)
    verify(case, staffed)
    witnesses = verify_development(case, staffed)
    return Recommendation(
        method, economic, staffed, witnesses, lower_bound(case, staffed)
    )


def one_shift(out, scene, probe, *, suite="heldout", jobs=50000):
    """Fresh single-cut demonstration using the measured publication path."""
    out.mkdir(parents=True, exist_ok=False)
    source = out / "source"
    checksum = capture(source, jobs, suite)
    cutoff = perf_counter()
    verdict, study = load_decision(ROOT)
    row, _, _, _ = run_cycle(
        source,
        out / "shift",
        Store(CAL, zone=ZONE),
        scene,
        verdict["selected"],
        "full",
        checksum,
        None,
        probe,
        cutoff_clock=cutoff,
        budget=CYCLE_BUDGET,
        policy=POLICY,
        crew=CREW,
    )
    receipt = row | dict(
        suite=suite, jobs=jobs, policy_revision=verdict["implementation"]
    )
    (out / "cycle.json").write_bytes(encode(receipt))
    require(row["within_900s"] is not False, "Ordinary board arrived late")
    require(row["preferences_preserved"] and row["verified"], "Verification failed")
    if jobs == study["size"] and suite == study["suite"]:
        expected = next(
            x
            for x in study["rows"]
            if x["scene"] == scene and x["method"] == verdict["selected"]
        )
        require(
            all(
                row[k] == expected[k]
                for k in (
                    "plan_id",
                    "board",
                    "forecast",
                    "cells",
                    "crew_id",
                    "penalty",
                    "known_priced",
                )
            )
            and row["inputs"]["normalized"] == expected["inputs"]["normalized"],
            "Single-cut result differs from the matched study",
        )
    return receipt


def main():
    from check_readiness import browser_probe

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--scene", choices=SCENES, default="removal")
    cli.add_argument("--suite", choices=SUITES, default="heldout")
    cli.add_argument("--jobs", type=int, choices=SIZES, default=50000)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    with browser_probe() as probe:
        row = one_shift(args.out, args.scene, probe, suite=args.suite, jobs=args.jobs)
    summary = {
        key: row[key]
        for key in (
            "method",
            "label",
            "status",
            "cutoff",
            "credit",
            "ordinary",
            "board_s",
            "forecast_s",
            "within_900s",
            "next_shift",
            "appointments",
            "protected",
            "penalty",
            "subtotal",
            "known_priced",
            "blocked",
            "crew",
        )
    }
    print(
        json.dumps(
            summary
            | dict(
                eligible=len(row["finishes"]),
                board=str(args.out / "shift" / "lead.html"),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
