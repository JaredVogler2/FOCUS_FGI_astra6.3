"""A mixed release test beyond both small-instance enumeration shortcuts.

Six aircraft share one fixture and one qualified mechanic. Two final
inspections on separate aircraft share one authorized inspector. Each
inspection also waits for work on another aircraft. Only the independent
oracle may enumerate all orders. There are 120 possible unpinned mechanic
orders and at most 30 ordered pairs of inspection starts.
"""

import argparse
from dataclasses import replace
import json
from random import Random

from experiments.coupled import evaluate_case, summarize
from fleet_cases import technician, unit, row, shared, DUE
from fleet_search import METHODS, SearchPolicy
from model import Booking, Edge, Rule

DEVELOPMENT = tuple(range(711, 723))
VALIDATION = tuple(range(5301, 5341))


def draw(seed):
    rng = Random(seed)
    terms = {}
    for a in "ABCDEFG" if seed % 4 == 0 else "ABCDEF":
        lag = rng.choice((0, 15, 45))
        terms[a] = Rule(
            (
                (0, rng.randrange(1, 20)),
                (rng.randrange(70, 210), rng.randrange(0, 23)),
                (rng.randrange(220, 380), rng.randrange(0, 32)),
            ),
            "handoff" if lag else "release",
            lag,
        )
    c = shared(terms, turns=6)
    roster = {
        **c.slots[0].roster,
        "QA": technician("QA", pool="quality", cert="witness"),
        "QA-other": technician("QA-other", pool="quality", cert="other"),
    }
    slots = tuple(
        replace(s, roster=roster, tools={"fixture": 1, "gauge": 1}) for s in c.slots
    )
    pairs = rng.sample(list("ABCDE"), 4)
    jobs = {}
    for a in "ABCDEF":
        jobs[a] = unit(
            a,
            minutes=rng.choice((30, 45, 60)),
            earliest=slots[rng.randrange(0, 2)].start if a == "E" else 0,
            parts=("stock",) if a == "A" else (),
            parents=(Edge("earlier"),) if a == "B" else (),
        )
    for a, b in zip(pairs[::2], pairs[1::2], strict=True):
        jobs[a + "-check"] = unit(
            a,
            minutes=rng.choice((15, 30, 45, 60)),
            roles=("quality",),
            tool="gauge",
            requirements=(("witness",),),
            parents=(Edge(a), Edge(b)),
            latest=slots[-1].end,
        )
    if "G" in terms:
        jobs["G"] = unit("G", parts=("pending",))
    return replace(
        c,
        rows=tuple(
            row(a, [k for k, j in jobs.items() if j.aircraft == a]) for a in terms
        ),
        slots=slots,
        jobs=jobs,
        locks=(Booking("F", slots[-1].start, ("Tech",)),),
        completed={"earlier": (DUE - 90, DUE - 15)},
        receipts=frozenset({"stock"}),
    )


def evaluate(seed, *, local=False):
    c = draw(seed)
    if len(c.jobs) <= SearchPolicy().exact_jobs or len(c.rows) <= 5:
        raise ValueError("This comparison must bypass both enumeration shortcuts")
    policy = SearchPolicy(close_cells=0, close_passes=1) if local else SearchPolicy()
    if local:
        policy = replace(
            policy, close_width=22, close_group=2, close_after=1, close_radius=1
        )
    result = evaluate_case(seed, c, METHODS, base_policy=policy)
    return result


def report(rows):
    stats = summarize(rows, METHODS)
    paired = {}
    for left, right in zip(METHODS, METHODS[1:]):
        counts = {}
        for kind in ("full", "partial"):
            field = "full_gap" if kind == "full" else "covered_gap"
            group = [
                r["results"]
                for r in rows
                if (r["optimum"] is None) == (kind == "partial")
            ]
            differences = [
                items[right][field] - items[left][field]
                for items in group
                if all(items[k][field] is not None for k in (left, right))
            ]
            counts[kind] = dict(
                wins=sum(d < 0 for d in differences),
                ties=differences.count(0),
                losses=sum(d > 0 for d in differences),
                incomparable=len(group) - len(differences),
                worst_regression=max([0, *differences]),
            )
        paired[right] = dict(incumbent=left, **counts)
    return dict(rows=rows, summary=stats, paired=paired)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--validation", action="store_true")
    cli.add_argument(
        "--local-only",
        action="store_true",
        help="Repeat the initial displacement screen without expanding small domains",
    )
    args = cli.parse_args()
    seeds = VALIDATION if args.validation else DEVELOPMENT
    print(
        json.dumps(
            report([evaluate(s, local=args.local_only) for s in seeds]),
            indent=2,
            sort_keys=True,
        )
    )
