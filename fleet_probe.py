"""Reproducible development checks. These are not end-to-end timing receipts."""

from dataclasses import replace
import argparse
import json
from pathlib import Path
from random import Random

from check_inspection_scale import CAL, pins, Store, attach
from experience_benchmark import load_labor
from fleet_baseline import baseline
from fleet_cases import six_aircraft, interlocked, reversal
from fleet_cost import known_subtotal
from fleet_dispatch import Network
from fleet_exchange import exchange
from fleet_oracle import exact
from fleet_search import optimize, SearchPolicy
from model import Rule
from verify import verify


def tiered(seed):
    rng = Random(seed)
    c = six_aircraft()
    rules = {}
    for a in c.rules:
        lag = rng.choice((0, 0, 15, 30))
        rules[a] = Rule(
            (
                (0, rng.randrange(1, 10)),
                (rng.randrange(1, 4) * 75, rng.randrange(1, 16)),
                (300, rng.randrange(1, 21)),
            ),
            "handoff" if lag else "release",
            lag,
        )
    return replace(c, rules=rules)


def small(seeds):
    tests = [
        ("six", six_aircraft()),
        ("forward", reversal()),
        ("reversed", reversal(True)),
        ("coupled", interlocked()),
        ("unknown", interlocked(blocked=True)),
    ]
    tests.extend((f"tiered-{seed}", tiered(seed)) for seed in seeds)
    for name, c in tests:
        n = Network(c)
        base = baseline(c)
        dispatch = n.generate(n.dispatch_order())
        local = exchange(n, base)
        result = optimize(c, policy=SearchPolicy(exact_jobs=0))
        guided = optimize(c, "capacity", policy=SearchPolicy(exact_jobs=0))
        closing = optimize(c, "closeout", policy=SearchPolicy(exact_jobs=0))
        second = optimize(c, "restart", policy=SearchPolicy(exact_jobs=0))
        if closing.status != "VERIFIED" or second.status != "VERIFIED":
            raise ValueError("Incomplete small closeout verification")
        proof = exact(c)
        outcomes = {}
        for label, p in (
            ("baseline", base),
            ("delay_raw", dispatch),
            ("assignment", local.plan),
            ("bounded_without_oracle", result.plan),
            ("capacity_without_oracle", guided.plan),
            ("closeout_without_oracle", closing.plan),
            ("restart_without_oracle", second.plan),
        ):
            verify(c, p)
            outcomes[label] = dict(
                total=p.total,
                subtotal=known_subtotal(p),
                gap=p.total - proof.lower_bound if p.total is not None else None,
            )
        yield dict(
            case=name,
            status=proof.status,
            optimum=proof.lower_bound,
            leaves=proof.feasible,
            covered_optimum=proof.covered_bound,
            selected=result.selected,
            results=outcomes,
        )


def control_source(home):
    doc = json.loads((home / "report.json").read_bytes())
    root = home / "source"
    c, _, _ = Store(CAL).pull(root, "initial", "full", pins(0))
    c, _ = load_labor(root, c, doc["labor"])
    c = attach(root, c, doc["inspections"])
    base = baseline(c)
    yield dict(case="control", total=base.total, placed=len(base.work))
    n = Network(c)
    order = n.dispatch_order()
    for seq in dict.fromkeys(
        (order, n.refine_order(order), tuple(sorted(base.finish, key=base.finish.get)))
    ):
        for mode in ("serial", "critical", "flow"):
            p = n.generate(seq, mode=mode)
            verify(c, p)
            yield dict(case=mode, order=seq, total=p.total, placed=len(p.work))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--control", type=Path)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--held-out", action="store_true")
    options.add_argument("--challenge", action="store_true")
    options.add_argument("--validation", action="store_true")
    args = parser.parse_args()
    tests = (
        control_source(args.control)
        if args.control
        else small(
            range(451, 471)
            if args.validation
            else range(231, 251)
            if args.challenge
            else range(210, 230)
            if args.held_out
            else range(10)
        )
    )
    print(json.dumps(list(tests), indent=2))
