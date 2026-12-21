"""Independent small coupled validation, separate from scale selection.

Each draw changes physical job lengths, inspection timing, task credentials,
the available shared mechanic, cross dependencies and economic tiers.
No choice of a draw depends on an algorithm's outcome.
"""

from dataclasses import replace
import argparse
import json
from random import Random

from fleet_bound import lower_bound
from fleet_cases import DUE, row, shared, technician, unit
from fleet_cost import compare, known_subtotal
from fleet_oracle import exact
from fleet_search import METHODS, SearchPolicy, optimize
from model import Booking, Edge, Holding, Rule
from verify import verify

DEVELOPMENT = tuple(range(91, 99))
HELD = tuple(range(1101, 1125))
ARMS = (
    *METHODS,
    "without_enumeration",
    "capacity_without_enumeration",
    "closeout_without_enumeration",
    "restart_without_enumeration",
)


def draw(seed):
    rng = Random(seed)
    blocked = seed % 4 == 0
    rules = {}
    for a in "ABCDE" if blocked else "ABCD":
        lag = rng.choice((0, 0, 30, 90))
        rules[a] = Rule(
            (
                (0, rng.randint(0, 8)),
                (rng.randint(85, 195), rng.randint(1, 21)),
                (rng.randint(230, 325), rng.randint(0, 28)),
            ),
            "handoff" if lag else "release",
            lag,
        )
    base = shared(rules, turns=6)
    special = Holding("restricted", DUE - 480, DUE + 1440)
    worker = technician("Tech")
    roster = {
        "Tech": replace(worker, holdings=worker.holdings + (special,)),
        "Other": technician("Other", cert="restricted"),
        "Reserve": technician("Reserve", cert="none"),
        "Witness": technician("Witness", "qa", "inspect"),
        "Backup": technician("Backup", "qa", "other"),
    }
    outside = rng.randrange(0, 5)
    slots = tuple(
        replace(
            s, roster=roster, external=(("Other", "outside"),) if i == outside else ()
        )
        for i, s in enumerate(base.slots)
    )

    def time():
        return rng.choice((30, 45, 60))

    ability = (("restricted",),)
    parent = rng.choice(("B-first", "B-last"))
    jobs = {
        "A-prep": unit(
            "A", minutes=time(), requirements=ability, parents=(Edge("outside-done"),)
        ),
        "A-inspect": unit(
            "A",
            minutes=30,
            roles=("qa",),
            tool="",
            requirements=(("inspect",),),
            parents=(Edge("A-prep", rng.choice(("OVERLAP", "SAME"))),),
        ),
        "A-last": unit(
            "A",
            minutes=time(),
            parents=(Edge("A-inspect"), Edge(parent)),
            latest=slots[4].end,
        ),
        "B-first": unit(
            "B",
            minutes=time(),
            parts=("received",),
            earliest=slots[rng.choice((0, 1))].start,
        ),
        "B-last": unit(
            "B", minutes=time(), parents=(Edge("B-first"),), requirements=ability
        ),
        "C": unit(
            "C",
            minutes=time(),
            latest=slots[rng.choice((2, 3, 4))].end,
            requirements=rng.choice((ability, (("fit",),))),
        ),
        "D": unit("D", minutes=time()),
    }
    if blocked:
        jobs["E"] = unit("E", parts=("missing",))
    return replace(
        base,
        slots=slots,
        jobs=jobs,
        rows=tuple(
            row(a, [k for k, j in jobs.items() if j.aircraft == a]) for a in rules
        ),
        locks=(Booking("D", slots[-1].start, ("Tech",)),),
        completed={"outside-done": (DUE - 45, DUE - 15)},
        receipts=frozenset({"received"}),
    )


def evaluate(seed):
    return evaluate_case(seed, draw(seed), ARMS)


def evaluate_case(seed, c, arms, *, base_policy=SearchPolicy()):
    oracle = exact(c)
    if oracle.plan is None or oracle.status not in (
        "OPTIMAL",
        "EXHAUSTED_WITH_UNKNOWNS",
    ):
        raise ValueError((seed, oracle.status, "Incomplete oracle"))
    verify(c, oracle.plan)
    bound = lower_bound(c, oracle.plan)
    if bound.covered > oracle.covered_bound:
        raise ValueError("Resource relaxation exceeded the covered optimum")
    results = {}
    for name in arms:
        method = (
            "search"
            if name == "without_enumeration"
            else name.removesuffix("_without_enumeration")
        )
        policy = base_policy if name in METHODS else replace(base_policy, exact_jobs=0)
        answer = optimize(c, method, policy=policy)
        p = answer.plan
        verify(c, p)
        diff = compare(oracle.plan, p)
        if diff.comparable and diff.covered_change < 0:
            raise ValueError("Checked plan beat the supposed optimum")
        results[name] = dict(
            status=answer.status,
            selected=answer.selected,
            verified=True,
            total=p.total,
            subtotal=known_subtotal(p),
            comparable=diff.comparable,
            lost_finish=diff.lost_finish,
            gained_finish=diff.gained_finish,
            lost_price=diff.lost_price,
            gained_price=diff.gained_price,
            covered_gap=diff.covered_change,
            full_gap=diff.total_change,
            blocked=p.blocked,
        )
    return dict(
        seed=seed,
        status=oracle.status,
        nodes=oracle.nodes,
        feasible=oracle.feasible,
        optimum=oracle.lower_bound,
        covered_optimum=oracle.covered_bound,
        resource_bound=bound.covered,
        results=results,
    )


def summarize(rows, arms=ARMS):
    summary = {}
    for name in arms:
        records = [x["results"][name] for x in rows]
        full = [r["full_gap"] for r in records if r["full_gap"] is not None]
        partial = [
            r["covered_gap"]
            for r in records
            if r["full_gap"] is None and r["comparable"]
        ]
        summary[name] = dict(
            full=len(full),
            matched_optimum=full.count(0),
            worst_gap=max(full, default=None),
            mean_gap=round(sum(full) / len(full), 1) if full else None,
            partial=len(partial),
            matched_partial=partial.count(0),
            worst_subtotal_gap=max(partial, default=None),
            unmatched=sum(not x["comparable"] for x in records),
            limit=sum(r["status"] == "LIMIT" for r in records),
        )
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--held-out", action="store_true")
    group.add_argument("--challenge", action="store_true")
    group.add_argument("--validation", action="store_true")
    args = cli.parse_args()
    rows = [
        evaluate(s)
        for s in (
            range(4001, 4025)
            if args.validation
            else range(3001, 3025)
            if args.challenge
            else HELD
            if args.held_out
            else DEVELOPMENT
        )
    ]
    print(
        json.dumps(dict(rows=rows, summary=summarize(rows)), indent=2, sort_keys=True)
    )
