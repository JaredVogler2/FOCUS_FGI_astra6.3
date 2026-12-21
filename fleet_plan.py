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
from whole_soi import check_links, check_schedule
from workload import encode


@dataclass(frozen=True)
class Recommendation:
    method: str
    economic: Solution
    staffed: Plan
    verified_opportunities: int
    bound: Bound


def plan(
    case,
    evidence,
    crew_policy,
    *,
    material=(),
    index=None,
    holds=(),
    arrival_policy=None,
    calendars=(),
    deadline=None,
):
    """Schedule with the measured ECD policy, physical and projected results separated.

    Pass raw, synthetic as-of part history and its exact operation index.
    Extra calendar batches must come from an authorized source. Deadline is
    an absolute monotonic time. Inspect publishable before using the result.
    """
    from forward_decision import summary
    from forward_solver import schedule

    if deadline is None:
        deadline = CYCLE_BUDGET.search_until(perf_counter())
    check_links(case)
    verdict, _ = summary()
    result = schedule(
        case,
        verdict["selected"],
        material=material,
        index=index,
        holds=holds,
        arrival_policy=arrival_policy,
        calendars=calendars,
        deadline=deadline,
        evidence=evidence,
        crew=crew_policy,
        policy=POLICY,
    )
    checked = result.checked
    check_schedule(checked.projection.physical, checked.firm)
    check_schedule(checked.projection.expected, checked.forecast)
    return result


def recommend(case, evidence, crew_policy, *, deadline=None, on_verified=None):
    """Arrivals-only control for an already normalized case without projections.

    A forecast has no dispatch authority. Pass a monotonic deadline for the
    economic stage, leaving time for crew verification and publication. An
    observer receives only independently verified economic incumbents.
    """
    check_links(case)
    verdict, _ = load_decision(ROOT)
    method = verdict["selected"]

    def observe(name, plan):
        # A subscriber may keep or annotate its own copy, even during a timeout.
        check_schedule(case, plan)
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
    check_schedule(case, staffed)
    witnesses = verify_development(case, staffed)
    return Recommendation(
        method, economic, staffed, witnesses, lower_bound(case, staffed)
    )


def one_shift(out, scene, probe, *, suite="heldout", jobs=50000, arrivals_only=False):
    """Fresh single-cut demonstration using the measured publication path."""
    out.mkdir(parents=True, exist_ok=False)
    source = out / "source"
    if arrivals_only:
        generate = capture
        deliver = run_cycle
        options = dict(policy=POLICY, crew=CREW)
    else:
        from forward_delivery import cycle as deliver
        from forward_source import capture as generate
        from forward_decision import summary

        options = {}
    checksum = generate(source, jobs, suite)
    cutoff = perf_counter()
    verdict, study = load_decision(ROOT) if arrivals_only else summary()
    row, _, _, _ = deliver(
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
        **options,
    )
    receipt = row | dict(
        suite=suite,
        jobs=jobs,
        policy_revision=verdict["implementation"],
        scenario=study["scenario"],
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
            and row["inputs"]["normalized"] == expected["inputs"]["normalized"]
            and (
                arrivals_only or row["availability_id"] == expected["availability_id"]
            ),
            "Single-cut result differs from the matched study",
        )
    return receipt


def main():
    from check_readiness import browser_probe

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--scene", choices=SCENES, default="busy")
    cli.add_argument(
        "--arrivals-only",
        action="store_true",
        help="Reproduce the earlier control without ECD projections",
    )
    cli.add_argument("--suite", choices=SUITES, default="heldout")
    cli.add_argument("--jobs", type=int, choices=SIZES, default=50000)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    with browser_probe() as probe:
        row = one_shift(
            args.out,
            args.scene,
            probe,
            suite=args.suite,
            jobs=args.jobs,
            arrivals_only=args.arrivals_only,
        )
    summary = {
        key: row[key]
        for key in (
            "method",
            "scenario",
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
                finished=len(row["known_finished"]),
                placed=row["placed"],
                availability=row.get("availability"),
                board=str(args.out / "shift" / "lead.html"),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
