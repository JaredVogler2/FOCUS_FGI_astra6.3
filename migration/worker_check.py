"""Exercise a private synthetic worker after the offline source and adapter checks.

No database, solver service or deployment is needed. --board starts a temporary
loopback HTTP server and checks the independently reconstructed cells in Chromium.
This smoke test is deliberately small and does not measure fleet throughput.
"""

import argparse
from contextlib import closing
from dataclasses import asdict, replace
from importlib.metadata import PackageNotFoundError, version
from itertools import groupby
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from fleet_baseline import baseline
from fleet_bound import lower_bound
from fleet_cases import six_aircraft
from fleet_search import optimize
from verify import check, verify
from whole_soi import check_schedule


def packages(board=False):
    """Use the declared worker pins. Exercise native libraries in the solve."""
    pins = Path(__file__).resolve().parents[1] / "requirements-fleet.txt"
    installed, issues = [], []
    names = {"scipy", "numpy"}
    if board:
        names.add("playwright")
    for entry in pins.read_text("utf-8").splitlines():
        name, _, wanted = entry.partition("==")
        if name not in names:
            continue
        names.remove(name)
        try:
            have = version(name)
        except PackageNotFoundError:
            have = "missing"
        installed.append(f"{name} {have}")
        if have != wanted:
            issues.append(f"{name} {have} (expected {wanted})")
    check(not names, "Worker pins are missing from requirements-fleet.txt")
    check(
        not issues,
        ", ".join(issues)
        + ". Use the approved wheels from requirements-fleet.txt, activate the worker environment and omit -S.",
    )
    return ", ".join(installed)


def solver():
    case = six_aircraft()
    control = baseline(case)
    check_schedule(case, control)
    solution = optimize(case, "restart")
    plan = solution.plan
    verify(case, plan)
    check_schedule(case, plan)
    bound = lower_bound(case, plan)
    check(control.total == 3600 and plan.total == 2925, "Unexpected six-aircraft cost")
    check(
        solution.status == "OPTIMAL"
        and solution.lower_bound == bound.total == plan.total
        and len(bound.aircraft) == 6,
        f"Six-aircraft proof unavailable ({solution.status}). Inspect the native solver libraries.",
    )
    return f"6 aircraft | control {control.total} | restart {plan.total} | {solution.status} | bound {bound.total}"


def sample():
    from forward_solver import schedule
    from migration.replay_slice import AFTERNOON, dispatch, read, seed
    from workload import digest, encode

    # Teach the adapter to hand over approved shifts lazily. The first shift
    # suffices here. The full finite calendar remains available if needed.
    with closing(sqlite3.connect(":memory:")) as db:
        seed(db)
        case, material, index = read(db, AFTERNOON)
        source = dict(
            normalized=digest(encode([AFTERNOON, list(db.iterdump())])),
            assumptions=digest(encode({a: asdict(r) for a, r in case.rules.items()})),
        )
    shifts = (tuple(g) for _, g in groupby(case.slots, lambda slot: slot.shift))
    result = schedule(
        replace(case, slots=next(shifts)),
        "restart",
        material=material,
        index=index,
        calendars=shifts,
    )
    checked = result.checked
    check(result.publishable, "Incomplete afternoon forecast")
    check_schedule(checked.projection.physical, checked.firm)
    check_schedule(checked.projection.expected, checked.forecast)
    check(dispatch(checked) == ["B-01", "B-02"], "Unexpected physical dispatch")
    return result, source


def board(probe):
    from forward_delivery import publish

    start = perf_counter()
    result, source = sample()
    with TemporaryDirectory() as folder:
        frozen, _, report = publish(
            result, source, Path(folder), probe, lambda: perf_counter() - start
        )
        check(
            report["display_rows"] == len(frozen.assignments) == 2,
            "Expected two visible assignments",
        )
    return "Desktop and phone | dispatch B-01, B-02 | forecast checked"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--board", action="store_true", help="Also verify local delivery in Chromium"
    )
    args = parser.parse_args()
    step = "worker"
    try:
        print("PASS", packages(args.board))
        print("PASS", solver())
        if args.board:
            step = "browser"
            from check_readiness import browser_probe

            with browser_probe() as probe:
                print("PASS", board(probe))
    except Exception as exc:
        print(f"FAIL {step} | {exc}", file=sys.stderr)
        if step == "browser":
            print(
                "Check CHROMIUM, Playwright, loopback access and the reported board error.",
                file=sys.stderr,
            )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
