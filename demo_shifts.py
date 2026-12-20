"""Consecutive synthetic 8-hour cuts. The CSV provides facts independent of dispatch."""

import csv
from dataclasses import replace
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import etrac
import workforce
from fgi_scope import Event, evaluate
from model import Booking, Case, Edge, Holding, Job, Person, Rule, Slot
from planner import solve
from shift_cycle import Completion, compare, freeze

SPAN = 480
PAST_SHIFTS = 42
START = int(datetime(2031, 3, 18, 6, tzinfo=timezone.utc).timestamp() / 60)
SHIFTS = ("day", "second", "night", "following")
TEAMS = ("Structures", "Systems", "Interiors", "Quality")
CARRY = ("WO-4120", "WO-4141", "WO-4162")


def utc(t):
    return datetime.fromtimestamp(t * 60, timezone.utc)


NAMES = [
    "Alex Morgan",
    "Sam Vega",
    "Jordan Lee",
    "Drew Park",
    "Taylor Gray",
    "Kai Rivera",
    "Cameron Bell",
    "Eden Ford",
    "Jamie Ross",
    "Skyler Brooks",
    "Casey Grant",
    "Robin Cole",
    "Emery Hall",
    "Dana Ellis",
    "Jules West",
    "Reese Lin",
    "Ari Chen",
    "Blair King",
    "Riley Lane",
    "Remy Cruz",
    "Avery Quinn",
    "Parker Young",
    "Jesse Wells",
    "Finley Reed",
]
# Distinct synthetic duty rosters. A name is the UI label. BEMSID anchors history.
ROSTERS = (
    NAMES,
    [
        "Avery Stone",
        "Jesse Gale",
        "Sam Blake",
        "Sage Quinn",
        "Cory Hart",
        "Kai York",
        "Sky Reed",
        "Ellis Lee",
        "Eden Hope",
        "Mel Stone",
        "Lou Allen",
        "Casey Young",
        "Blair Vega",
        "Kris Lane",
        "Pat Moore",
        "Jess Hall",
        "Val Hill",
        "Flynn Ray",
        "Jamie Kent",
        "Alex Reese",
        "Morgan Lake",
        "Max Taylor",
        "Dale Gray",
        "Vic Cross",
    ],
    [
        "Ari Perry",
        "Kim Moore",
        "Cameron Finch",
        "Lynn Star",
        "Alix Tate",
        "Jay West",
        "Max Dean",
        "Marley Dale",
        "Asa Park",
        "Ali Shaw",
        "Elliot Key",
        "Lee Carter",
        "Robin Ray",
        "Ren Jones",
        "Sky Lane",
        "Casey Neal",
        "River West",
        "Sam Hale",
        "Jules Kim",
        "Kendall Lake",
        "Remi Avery",
        "Alex King",
        "Dylan Nash",
        "Reese Hill",
    ],
)
# Operation, pool, zero-based predecessors. Explicit QA and release branches.
TEMPLATE = [
    ("Fit forward access panel", 0, ()),
    ("Route power harness", 1, ()),
    ("Align cabin rails", 2, ()),
    ("Inspect panel clearance", 3, (0,)),
    ("Terminate power leads", 1, (1,)),
    ("Install cabin partitions", 2, (2,)),
    ("Verify structural fasteners", 0, (3,)),
    ("Test power continuity", 3, (4,)),
    ("Fit aisle trim", 2, (5,)),
    ("Close equipment bay", 0, (6, 7)),
    ("Inspect cabin finish", 3, (8,)),
    ("Complete release inspection", 3, (9, 10)),
]


def fixture():
    fleet = [f"AC-{201 + i}" for i in range(12)]
    rosters = [
        {
            name: Person(
                TEAMS[i // 6],
                team=TEAMS[i // 6],
                bemsid=f"SIM-M{24 * duty + i + 1:03}",
                holdings=(
                    Holding(workforce.CERTS[TEAMS[i // 6]], START, START + 30000),
                ),
            )
            for i, name in enumerate(names)
        }
        for duty, names in enumerate(ROSTERS)
    ]
    events, jobs, rules, labels = [], {}, {}, {}
    shortages = [p for p in etrac.current(START) if p["active"]]

    def event(a, k, v):
        events.append(Event(utc(START - 1440), len(events), a, k, v))

    def key(i, n):
        return f"WO-{4100 + i * 20 + n}"

    for i, a in enumerate(fleet):
        event(a, "scheduled_date", f"2031-03-{18 - (i * 3) % 5:02}")
        rate = [12, 7, 9, 10, 4, 6, 8, 7, 5, 3, 2, 4][i]
        rules[a] = Rule(((0, rate),), "release")
        for n, (title, pool, parents) in enumerate(TEMPLATE):
            k = key(i, n)
            event(a, "open_job", k)
            parts = tuple(p["id"] for p in shortages if p["job"] == k)
            for p in shortages:
                if p["job"] == k:
                    p["aircraft"] = a
            jobs[k] = Job(
                a,
                45 if pool == 3 else 90,
                (TEAMS[pool],) * (2 if n == 5 else 1),
                tuple(Edge(key(i, p)) for p in parents),
                parts,
                "Test cart" if n == 7 else "",
                rework=n in [6, 8],
                hold=(i, n) in [(2, 2), (7, 6)],
                team=TEAMS[pool],
                requirements=((workforce.CERTS[TEAMS[pool]],),),
            )
            labels[k] = title
    slots = tuple(
        Slot(
            START + SPAN * s + offset,
            START + SPAN * s + offset + 120,
            s,
            frozenset(fleet),
            rosters[s % 3],
            {"Test cart": 2},
        )
        for s in range(16)
        for offset in (15, 165, 330)
    )
    rows = evaluate(events, utc(START), "UTC")
    case = Case(
        rows,
        jobs,
        slots,
        START,
        "UTC",
        rules,
        locks=(
            Booking(key(0, 0), START + 15, (NAMES[0],)),
            Booking(key(1, 1), START + 15, (NAMES[6],)),
        ),
    )
    return case, labels, shortages


def observations():
    with (
        Path(__file__)
        .with_name("fixtures")
        .joinpath("synthetic_completions.csv")
        .open() as f
    ):
        result = []
        index = etrac.demo_index()
        for r in csv.DictReader(f):
            if etrac.Operation(r["line_number"], r["soi"]) != index.get(r["soi"]):
                raise ValueError("unknown completion line / SOI")
            result.append(
                Completion(
                    r["soi"],
                    r["aircraft"],
                    etrac.minute(r["finished"]),
                    etrac.minute(r["observed"]),
                )
            )
        return tuple(result)


def incoming(when):
    return tuple(c for c in observations() if when < c.observed <= when + SPAN)


def advance(c, labels, observed):
    """Replay as-of events and new material facts, then build an independent next plan input."""
    at = c.cutoff + SPAN
    jobs = c.jobs.copy()
    labels = labels.copy()
    events = []

    def add(t, a, kind, k):
        events.append(Event(utc(t), len(events), a, kind, k))

    for r in c.rows:
        if r.scheduled_date:
            add(c.cutoff, r.aircraft, "scheduled_date", str(r.scheduled_date))
        for k in r.open_jobs:
            add(c.cutoff, r.aircraft, "open_job", k)
        for x in r.active_constraints:
            add(c.cutoff, r.aircraft, "add_constraint", x)
    if at == START + SPAN:
        jobs["WO-4340"] = Job(
            "AC-201",
            90,
            ("Structures",),
            rework=True,
            team="Structures",
            requirements=((workforce.CERTS["Structures"],),),
        )
        labels["WO-4340"] = "Recheck aft trim attachment"
        add(at - 45, "AC-201", "open_job", "WO-4340")
    completed = c.completed.copy()
    open_ids = {k for r in c.rows for k in r.open_jobs}
    for fact in observed:
        if fact.observed > at:
            continue
        if (
            fact.job not in open_ids
            or jobs[fact.job].aircraft != fact.aircraft
            or not c.cutoff < fact.finished <= fact.observed
        ):
            raise ValueError("invalid shift completion identity or time")
        open_ids.remove(fact.job)
        add(fact.finished, fact.aircraft, "complete_job", fact.job)
        completed[fact.job] = (fact.finished - jobs[fact.job].minutes, fact.finished)
    rows = evaluate(events, utc(at), c.zone)
    shortages = []
    records = etrac.current(at)
    for r in records:
        if r["active"]:
            r["aircraft"] = jobs[r["job"]].aircraft
            shortages.append(r)
    for k, j in jobs.items():
        impacts = tuple(
            p["id"] for p in records if p["job"] == k and p["status"] != "removed"
        )
        jobs[k] = replace(j, parts=impacts)
    slots = tuple(s for s in c.slots if s.start >= at)
    receipts = frozenset(r["id"] for r in records if r["status"] == "received")
    # Second shift reservations are new input facts, never promotions from the forecast.
    locks = (
        (
            Booking("WO-4101", at + 15, (ROSTERS[1][6],)),
            Booking("WO-4141", at + 15, (ROSTERS[1][7],)),
        )
        if at == START + SPAN
        else ()
    )
    return (
        replace(
            c,
            rows=rows,
            jobs=jobs,
            cutoff=at,
            slots=slots,
            completed=completed,
            receipts=receipts,
            locks=locks,
        ),
        labels,
        shortages,
    )


def historical_inputs(template):
    """Build small training shifts with actual bookings, carryover and separate completion evidence."""
    first = START - PAST_SHIFTS * SPAN
    slots = template.slots[:3]
    rosters = [
        {
            name: replace(
                p, holdings=tuple(replace(h, start=first) for h in p.holdings)
            )
            for name, p in s.roster.items()
        }
        for s in template.slots[:9:3]
    ]
    waiting = {}
    previous = ()
    for i in range(PAST_SHIFTS):
        at = first + i * SPAN
        jobs = waiting.copy()
        if i == PAST_SHIFTS - 1:
            jobs.update({k: template.jobs[k] for k in CARRY})
        for n, team in enumerate(TEAMS):
            count = 7 - sum(j.roles == (team,) for j in jobs.values())
            for extra in range(count):
                k = f"H-{i:02}-{n}-{extra}"
                jobs[k] = Job(
                    "TRAIN",
                    90,
                    (team,),
                    team=team,
                    requirements=((workforce.CERTS[team],),),
                )
        aircraft = frozenset(j.aircraft for j in jobs.values())
        windows = tuple(
            replace(
                s,
                start=at + s.start - START,
                end=at + s.end - START,
                allowed=aircraft,
                roster=rosters[i % 3],
            )
            for s in slots
        )
        events = [
            Event(utc(at), idx, a, "scheduled_date", str(utc(at).date()))
            for idx, a in enumerate(sorted(aircraft))
        ]
        events.extend(
            Event(utc(at), idx + 10, j.aircraft, "open_job", k)
            for idx, (k, j) in enumerate(jobs.items())
        )
        case = Case(
            evaluate(events, utc(at), "UTC"),
            jobs,
            windows,
            at,
            "UTC",
            {a: Rule(((0, 1),), "release") for a in aircraft},
            completed={d.job: (d.finished - 90, d.finished) for d in previous},
        )
        plan = solve(case)
        frozen = freeze(
            case,
            plan,
            at + SPAN,
            previous,
            lines=etrac.demo_index(),
            organization=workforce.ORG,
        )
        yield frozen
        # An explicit group of unfinished work rolls into the next source census.
        if i == PAST_SHIFTS - 1:
            missing = set(CARRY)
        else:
            missing = {
                a.job
                for n, a in enumerate(frozen.assignments)
                if (n * 11 + i * 3) % 28 < (8 - (i % 14) // 3 + (i % 3))
            }
        waiting = {k: jobs[k] for k in sorted(missing)}
        previous = tuple(
            Completion(a.job, a.aircraft, a.end, a.end + 10)
            for a in frozen.assignments
            if a.job not in missing
        )
    yield previous


@lru_cache(maxsize=1)
def training():
    *baselines, previous = historical_inputs(fixture()[0])
    return tuple(baselines), previous


def bundle(shift, clocks=None):
    if shift not in SHIFTS:
        raise ValueError("Unknown synthetic shift")
    c, labels, parts = fixture()
    frozen, prev = training()
    c = replace(c, completed={d.job: (d.finished - 90, d.finished) for d in prev})
    sequence = list(frozen)
    for i in range(SHIFTS.index(shift) + 1):
        if i:
            prev = incoming(c.cutoff)
            c, labels, parts = advance(c, labels, prev)
        labor = workforce.history(c, records=clocks)
        plan = solve(c, experience=labor)
        sequence.append(
            freeze(
                c,
                plan,
                c.cutoff + SPAN,
                prev,
                etrac.current(c.cutoff),
                lines=etrac.demo_index(),
                organization=workforce.ORG,
                labor=workforce.revision(labor),
            )
        )
    return c, labels, parts, plan, sequence


def reports(sequence):
    return [
        compare(before, after.source) for before, after in zip(sequence, sequence[1:])
    ]
