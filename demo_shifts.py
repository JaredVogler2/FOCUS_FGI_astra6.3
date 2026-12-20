"""Consecutive synthetic 12-hour cuts. The CSV provides facts independent of dispatch."""

import csv
from dataclasses import replace
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import etrac
from fgi_scope import Event, evaluate
from model import Booking, Case, Job, Rule
from planner import solve
from shift_cycle import Completion, compare, freeze

SPAN = 720
START = int(datetime(2031, 3, 18, 6, tzinfo=timezone.utc).timestamp() / 60)
SHIFTS = ("day", "night", "following")
TEAMS = ("Structures", "Systems", "Interiors", "Quality")
CARRY = ("WO-4120", "WO-4141", "WO-4162")


def utc(t):
    return datetime.fromtimestamp(t * 60, timezone.utc)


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
        jobs["WO-4340"] = Job("AC-201", 90, ("Structures",), rework=True)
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
    # Night shift reservations are new input facts, never promotions from the forecast.
    locks = (
        (
            Booking("WO-4101", at + 15, ("Cameron Bell",)),
            Booking("WO-4141", at + 15, ("Eden Ford",)),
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
    first = START - 14 * SPAN
    slots = template.slots[:3]
    roster = {
        name: replace(p, holdings=tuple(replace(h, start=first) for h in p.holdings))
        for name, p in slots[0].roster.items()
    }
    waiting = {}
    previous = ()
    for i in range(14):
        at = first + i * SPAN
        jobs = waiting.copy()
        if i == 13:
            jobs.update({k: template.jobs[k] for k in CARRY})
        for n, team in enumerate(TEAMS):
            count = 7 - sum(j.roles == (team,) for j in jobs.values())
            for extra in range(count):
                k = f"H-{i:02}-{n}-{extra}"
                jobs[k] = Job(
                    "TRAIN",
                    90,
                    (team,),
                    requirements=(("inspect",),) if team == "Quality" else (),
                )
        aircraft = frozenset(j.aircraft for j in jobs.values())
        windows = tuple(
            replace(
                s,
                start=at + s.start - START,
                end=at + s.end - START,
                allowed=aircraft,
                roster=roster,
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
        frozen = freeze(case, plan, at + SPAN, previous)
        yield frozen
        # An explicit group of unfinished work rolls into the next source census.
        if i == 13:
            missing = set(CARRY)
        else:
            missing = {
                a.job
                for n, a in enumerate(frozen.assignments)
                if (n * 11 + i * 3) % 28 < (8 - i // 3 + (i % 3))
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
    from operations import fixture

    *baselines, previous = historical_inputs(fixture()[0])
    return tuple(baselines), previous


def bundle(shift):
    from operations import fixture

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
        plan = solve(c)
        sequence.append(freeze(c, plan, c.cutoff + SPAN, prev, etrac.current(c.cutoff)))
    return c, labels, parts, plan, sequence


def reports(sequence):
    return [
        compare(before, after.source) for before, after in zip(sequence, sequence[1:])
    ][-14:]
