"""Synthetic workforce directory, organizational positions and clock fixture."""

import csv
from pathlib import Path

from etrac import minute, stamp
from experience import Clock, History, TouchPolicy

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


def history(case, policy=POLICY):
    # Complete coverage is an explicit synthetic assumption for this roster and SOI census.
    roster = case.slots[0].roster
    if not all(p.bemsid for p in roster.values()):
        raise ValueError("synthetic roster missing mechanic ID")
    return History(
        case.cutoff, clocks(), [p.bemsid for p in roster.values()], case.jobs, policy
    )


def directory(case, plan, labels):
    h = history(case)
    by_person = {}
    roster = case.slots[0].roster
    for name, p in roster.items():
        by_person[p.bemsid] = dict(
            name=name,
            bemsid=p.bemsid,
            **department(p.team or p.pool),
            role=p.pool,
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


def posted(cutoff, bemsid, soi, employees, sois):
    h = History(cutoff, clocks(), employees, sois)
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
