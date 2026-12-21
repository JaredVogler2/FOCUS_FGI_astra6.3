"""Synthetic workforce directory, organizational positions and clock fixture."""

import csv
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from etrac import minute, stamp
from experience import Clock, History, TouchPolicy
from shift_calendar import credit
from shift_cycle import fingerprint

# These are illustrative positions, with no managers or production crosswalk.
ORG = {
    "Structures": ("Position A", "Assembly"),
    "Systems": ("Position B", "Assembly"),
    "Interiors": ("Position C", "Completion"),
    "Quality": ("Position C", "Completion"),
}
CERTS = {
    "Structures": "structure-fit",
    "Systems": "systems-fit",
    "Interiors": "interior-fit",
    "Quality": "inspect",
}
POLICY = TouchPolicy(critical_minutes=90)
FEED = Path(__file__).with_name("fixtures") / "synthetic_clock.csv"


def department(team):
    position, unit = ORG[team]
    return dict(team=team, superintendent=position, mbu=unit)


def clocks():
    with FEED.open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            yield Clock(
                r["transaction_id"],
                r["bemsid"],
                r["soi"],
                minute(r["clock_in"]),
                minute(r["clock_out"]),
                minute(r["recorded_at"]),
                r["status"],
            )


def census(case):
    # Membership in this history census never authorizes work in any particular slot.
    return {name: p for slot in case.slots for name, p in slot.roster.items()}


def history(case, policy=POLICY, *, records=None):
    # Complete coverage is an explicit synthetic assumption for this roster and SOI census.
    roster = census(case)
    if not all(p.bemsid for p in roster.values()):
        raise ValueError("synthetic roster missing mechanic ID")
    return History(
        case.cutoff,
        clocks() if records is None else records,
        [p.bemsid for p in roster.values()],
        [k for k in case.jobs if case.is_operation(k)],
        policy,
    )


def revision(h):
    """Bind the decision to the as-of labor evidence, its coverage and its policy."""
    return fingerprint(
        dict(
            cutoff=h.cutoff,
            employees=sorted(h.employees),
            sois=sorted(h.sois),
            pools=sorted(h.policy.pools),
            critical_minutes=h.policy.critical_minutes,
            records=[asdict(r) for key in sorted(h.records) for r in h.records[key]],
        )
    )


def directory(case, plan, labels, h):
    by_person = {}
    roster = census(case)
    duties = {n: set() for n in roster}
    for s in case.slots:
        number = credit(datetime.fromtimestamp(s.start * 60, timezone.utc), case.zone)[
            "shift_number"
        ]
        for n in s.roster:
            duties[n].add(number)
    for name, p in roster.items():
        by_person[p.bemsid] = dict(
            name=name,
            bemsid=p.bemsid,
            **department(p.team or p.pool),
            role=p.pool,
            on_shift=name in case.slots[0].roster,
            shift_numbers=sorted(duties[name]),
            qualifications=[
                dict(name=x.name, start=stamp(x.start), end=stamp(x.end))
                for x in p.holdings
                if x.active
            ],
            assignments=[],
            history=[],
        )
    for k, choice in plan.crew_choices.items():
        for key in choice["bemsids"]:
            by_person[key]["assignments"].append(k)
    for entry in h.summary():
        key = entry["bemsid"]
        k = entry["soi"]
        by_person[key]["history"].append(
            dict(
                **entry,
                last_clock=stamp(entry["last_end"]),
                task=labels[k],
                aircraft=case.jobs[k].aircraft,
            )
        )
    return list(by_person.values())


def posted(cutoff, bemsid, soi, employees, sois, records):
    h = History(cutoff, records, employees, sois)
    return [
        dict(
            transaction_id=r.transaction,
            bemsid=r.bemsid,
            soi=r.soi,
            start=stamp(r.start),
            end=stamp(r.end),
            recorded=stamp(r.recorded),
            minutes=r.end - r.start,
        )
        for r in h.records.get((bemsid, soi), ())
    ]
