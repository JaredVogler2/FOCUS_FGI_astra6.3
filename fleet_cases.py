"""Small, fixed synthetic fixture families. No operation numbers from any external system."""

from dataclasses import replace
from datetime import date, datetime, timezone

from fgi_scope import Result
from model import Booking, Case, Edge, Holding, Job, Person, Rule, Slot

DUE = int(datetime(2031, 1, 2, tzinfo=timezone.utc).timestamp() / 60)
GOAL = date(2031, 1, 1)


def row(aircraft, keys):
    return Result(aircraft, GOAL, tuple(keys), (), "in_scope")


def technician(name, pool="work", cert="fit", *, team="shop", budget=450):
    return Person(
        pool=pool,
        team=team,
        bemsid="SIM-" + name,
        budget=budget,
        holdings=(Holding(cert, DUE - 480, DUE + 1440),),
    )


def unit(aircraft, **kwargs):
    return replace(
        Job(aircraft, 60, team="shop", requirements=(("fit",),), tool="fixture"),
        **kwargs,
    )


def shared(rules, *, turns=None):
    roster = {
        "Tech": technician("Tech"),
        "Reserve": technician("Reserve", cert="other"),
    }
    slots = tuple(
        Slot(
            DUE + 15 + 75 * i,
            DUE + 90 + 75 * i,
            0,
            frozenset(rules),
            roster,
            {"fixture": 1},
        )
        for i in range(turns or len(rules))
    )
    return Case(
        tuple(row(a, (a,)) for a in rules),
        {a: unit(a) for a in rules},
        slots,
        DUE,
        "UTC",
        rules,
    )


def six_aircraft():
    """Reconstruct the requested totals using six turns on a single certified resource.

    A's highest marginal rate only applies after 150 minutes. Peak-rate sorting
    puts A before B even though the first 75-minute delay is much cheaper on A.
    """
    return shared(
        {
            "A": Rule(((0, 1), (150, 11)), "release"),
            "B": Rule(((0, 10),), "release"),
            "C": Rule(((0, 4),), "release"),
            **{a: Rule(((0, 1),), "release") for a in "DEF"},
        }
    )


def reversal(reverse=False):
    """A is earlier in the starting sequence. Change only the second tier."""
    a, b = (10, 1) if reverse else (1, 10)
    return shared(
        {
            "A": Rule(((0, 2), (75, a), (150, 12)), "release"),
            "B": Rule(((0, 2), (75, b), (150, 12)), "release"),
        }
    )


def interlocked(*, blocked=False):
    """Shared tool, quality overlap, cross-aircraft predecessor, tight windows and a lock."""
    rules = {
        "A": Rule(((0, 1), (150, 9)), "handoff", 15),
        "B": Rule(((0, 7), (180, 12)), "release"),
        "C": Rule(((0, 3),), "release"),
    }
    if blocked:
        rules["D"] = Rule(((0, 100),), "release")
    c = shared(rules, turns=5)
    roster = {
        **c.slots[0].roster,
        "QA": technician("QA", "quality", "inspect"),
        "Spare": technician("Spare", "quality", "other"),
    }
    slots = tuple(replace(s, roster=roster) for s in c.slots)
    jobs = {
        "A-prep": unit("A", latest=DUE + 225),
        "A-witness": unit(
            "A",
            minutes=30,
            roles=("quality",),
            requirements=(("inspect",),),
            parents=(Edge("A-prep", "SAME"),),
            tool="",
        ),
        "A-close": unit("A", parents=(Edge("A-witness"), Edge("B")), latest=DUE + 300),
        "B": unit("B", parts=("stock",), latest=DUE + 150),
        "C": unit("C", earliest=DUE + 240),
    }
    if blocked:
        jobs["D"] = unit("D", parts=("unreceived",))
    return replace(
        c,
        jobs=jobs,
        slots=slots,
        receipts=frozenset({"stock"}),
        rows=tuple(
            row(a, [k for k, j in jobs.items() if j.aircraft == a]) for a in rules
        ),
        locks=(Booking("C", slots[3].start, ("Tech",)),),
    )
