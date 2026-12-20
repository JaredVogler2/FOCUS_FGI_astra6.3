"""Deterministic, synthetic read models for the FGI workspace."""

import json
from collections import defaultdict
from dataclasses import replace
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from hashlib import sha256

from fgi_scope import Event, evaluate
from model import Booking, Case, Edge, Holding, Job, Person, Rule, Slot
from planner import solve
from verify import verify

UTC = timezone.utc
CUT = int(datetime(2031, 3, 18, 6, tzinfo=UTC).timestamp() / 60)
TEAMS = ["Structures", "Systems", "Interiors", "Quality"]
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
SUPPLY = {
    (0, 1): ("Connector kit", "PK-108", 32, 8),
    (3, 0): ("Panel seal", "PK-216", 19, 5),
    (6, 5): ("Partition bracket", "PK-317", 10, 13),
    (8, 8): ("Trim clip set", "PK-441", 6, None),
    (10, 4): ("Terminal block", "PK-512", 3, 21),
}
SOURCES = {
    "scope": "Synthetic event ledger • scheduled 744, open work and active holds",
    "plan": "FGI solve + independent verification • named next-shift assignments",
    "forecast": "Verified finite-horizon simulation • conditional on unchanged facts",
    "materials": "Synthetic shortage ledger • required parts, need times and estimates. Only confirmed receipts release work.",
    "performance": "Synthetic frozen shift ledger • standard person-minutes, verified earnings and relief",
    "feedback": "Local review log • reported exceptions and dispositions, never an approved network edit",
    "policy": "Synthetic escalation rates in units per hour of additional late time • final release milestone",
}


def stamp(t):
    return (
        datetime.fromtimestamp(t * 60, UTC).isoformat(timespec="minutes")
        if t is not None
        else None
    )


def fixture():
    fleet = [f"AC-{201 + i}" for i in range(12)]
    roster = {
        name: Person(
            TEAMS[i // 6],
            holdings=(Holding("inspect", CUT, CUT + 30000),) if i >= 18 else (),
        )
        for i, name in enumerate(NAMES)
    }
    events, jobs, rules, labels, shortages = [], {}, {}, {}, []

    def event(a, k, v):
        events.append(
            Event(datetime.fromtimestamp((CUT - 1440) * 60, UTC), len(events), a, k, v)
        )

    def key(i, n):
        return f"WO-{4100 + i * 20 + n}"

    for i, a in enumerate(fleet):
        event(a, "scheduled_date", f"2031-03-{18 - (i * 3) % 5:02}")
        rate = [12, 7, 9, 10, 4, 6, 8, 7, 5, 3, 2, 4][i]
        rules[a] = Rule(((0, rate),), "release")
        for n, (title, pool, parents) in enumerate(TEMPLATE):
            k = key(i, n)
            event(a, "open_job", k)
            parts = ()
            if (i, n) in SUPPLY:
                name, part, late, eta = SUPPLY[i, n]
                shortages.append(
                    dict(
                        id=part,
                        name=name,
                        job=k,
                        aircraft=a,
                        late=late,
                        need=stamp(CUT - late * 60),
                        eta=stamp(CUT + eta * 60) if eta else None,
                    )
                )
                parts = (part,)
            jobs[k] = Job(
                a,
                45 if pool == 3 else 90,
                (TEAMS[pool],) * (2 if n == 5 else 1),
                tuple(Edge(key(i, p)) for p in parents),
                parts,
                "Test cart" if n == 7 else "",
                rework=n in [6, 8],
                hold=(i, n) in [(2, 2), (7, 6)],
                requirements=(("inspect",),) if pool == 3 else (),
            )
            labels[k] = title
    slots = tuple(
        Slot(
            CUT + 720 * s + offset,
            CUT + 720 * s + offset + 120,
            s,
            frozenset(fleet),
            roster,
            {"Test cart": 2},
        )
        for s in range(16)
        for offset in (15, 165, 330)
    )
    rows = evaluate(events, datetime.fromtimestamp(CUT * 60, UTC), "UTC")
    case = Case(
        rows,
        jobs,
        slots,
        CUT,
        "UTC",
        rules,
        locks=(
            Booking(key(0, 0), CUT + 15, (NAMES[0],)),
            Booking(key(1, 1), CUT + 15, (NAMES[6],)),
        ),
    )
    return case, labels, shortages


def grade(rows):
    """Pool standard minutes before rounding. Incomplete evidence withholds score."""
    if not rows or any(r.get(k) is None for r in rows for k in "BEPXS"):
        return None
    for row in rows:
        b, e, p, x, s = (row[k] for k in "BEPXS")
        if (
            any(type(v) is not int or v < 0 for v in (b, e, p, x, s))
            or p + e > b
            or s > b
        ):
            raise ValueError("inconsistent minute ledger")
    b, e, p, x, s = (sum(row[k] for row in rows) for k in "BEPXS")
    if b == e:
        return None
    net = Decimal(b - e)
    v = 60 * min(1, Decimal(p + x) / net) + 40 * Decimal(p) / net - 10 * Decimal(s) / b
    return float(
        max(Decimal(0), min(Decimal(100), v)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
    )


def history():
    rows = []
    for i, level in enumerate([66, 71, 69, 76, 79, 74, 73, 78, 83, 80, 86, 82, 84, 88]):
        for j, team in enumerate(TEAMS):
            b = 2400 - 180 * j
            e = 30 * ((i + j) % 5)
            p = int((b - e) * (level + [3, -9, -2, 4][j] + (i * j) % 4) / 100)
            rows.append(
                dict(
                    team=team,
                    at=stamp(CUT - (14 - i) * 720),
                    B=b,
                    E=e,
                    P=p,
                    X=25 * ((i + j) % 4),
                    S=30 * ((i + 2 * j) % 3),
                )
            )
    return rows


def snapshot(case=None, labels=None, shortages=None):
    if case is None:
        case, labels, shortages = fixture()
    shortages = [dict(p) for p in shortages or []]
    plan = solve(case)
    verify(case, plan)
    bookings = {b.key: b for b in plan.work}
    lead = {s.start for s in case.slots if s.shift == case.slots[0].shift}
    children = defaultdict(list)
    for k, j in case.jobs.items():
        for edge in j.parents:
            children[edge.parent].append(k)

    def descendants(k):
        seen = set()
        stack = list(children[k])
        while stack:
            child = stack.pop()
            if child not in seen and child != k:
                seen.add(child)
                stack.extend(children[child])
        return sorted(seen)

    active = {k for r in case.rows if r.status == "in_scope" for k in r.open_jobs}
    jobs = []
    for k in sorted(active):
        j = case.jobs[k]
        b = bookings.get(k)
        linked = [child for child in descendants(k) if child in active]
        a = j.aircraft
        # Synthetic constant rate. Unknown completion is never priced as zero.
        rule = case.rules.get(a)
        rate = rule.curve[0][1] * 60 if rule and len(rule.curve) == 1 else None
        status = "Blocked" if not b else "This shift" if b.start in lead else "Forecast"
        jobs.append(
            dict(
                id=k,
                title=labels.get(k, k),
                team=j.roles[0],
                aircraft=a,
                rate=rate,
                status=status,
                crew=list(b.crew) if b else [],
                start=stamp(b.start) if b else None,
                end=stamp(b.start + j.minutes) if b else None,
                minutes=j.minutes,
                tool=j.tool,
                protected=b in case.locks,
                parts=list(j.parts),
                parents=[e.parent for e in j.parents],
                children=children[k],
                downstream=linked,
                reason=plan.blocked.get(k),
                rework=j.rework,
            )
        )
    jobs.sort(
        key=lambda j: (
            -(j["rate"] or 0),
            -len(j["downstream"]),
            j["start"] or "~",
            j["id"],
        )
    )
    for n, j in enumerate(jobs):
        j["rank"] = n + 1
    fleet = []
    for r in case.rows:
        if r.status != "in_scope":
            continue
        a = r.aircraft
        group = [j for j in jobs if j["aircraft"] == a]
        fleet.append(
            dict(
                id=a,
                goal=str(r.scheduled_date),
                finish=stamp(plan.finish[a]),
                cost=plan.penalties[a],
                rate=group[0]["rate"],
                open=len(group),
                blocked=sum(j["status"] == "Blocked" for j in group),
                shift=sum(j["status"] == "This shift" for j in group),
            )
        )
    # Keep confirmed-receipt scenarios isolated from the accepted plan.
    for p in shortages or []:
        p["scenario"] = receipt_impact(case, plan, p)
    ledger = history()
    data = dict(
        cutoff=stamp(case.cutoff),
        jobs=jobs,
        fleet=fleet,
        parts=shortages or [],
        history=ledger,
        trend=[
            dict(at=ledger[n]["at"], score=grade(ledger[n : n + 4]))
            for n in range(0, len(ledger), 4)
        ],
        teams=[
            dict(name=t, score=grade([r for r in ledger[-4:] if r["team"] == t]))
            for t in TEAMS
        ],
        sources=SOURCES,
        penalty=plan.total,
        synthetic=True,
    )
    data["revision"] = sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[
        :16
    ]
    return data


def customer(data):
    return dict(
        cutoff=data["cutoff"],
        revision=data["revision"],
        synthetic=True,
        fleet=[
            {key: r[key] for key in ("id", "goal", "finish", "open", "blocked")}
            for r in data["fleet"]
        ],
    )


def receipt_impact(c, baseline, part):
    """Verified scenario with one additional receipt and the same protected slots."""
    proposed = replace(c, receipts=c.receipts | {part["id"]})
    alternative = solve(proposed)
    verify(proposed, alternative)
    a = part["aircraft"]
    lead = {s.start for s in c.slots if s.shift == c.slots[0].shift}
    before = {b.key: b for b in baseline.work if b.start in lead}
    after = {b.key: b for b in alternative.work if b.start in lead}
    newly_placed = sorted(set(baseline.blocked) - set(alternative.blocked))
    # Do not claim fleet savings when the population with known costs changes.
    return dict(
        assumption="Confirmed receipt at cutoff",
        verified=True,
        release=stamp(alternative.finish[a]),
        cost=alternative.penalties[a],
        newly_placed=newly_placed,
        displaced=sorted(k for k, b in before.items() if after.get(k) != b),
        moved_later=sorted(
            k
            for k, t in baseline.finish.items()
            if t is not None
            and (alternative.finish[k] is None or alternative.finish[k] > t)
        ),
        protected_kept=len(set(c.locks) & set(alternative.work)),
        coverage=sum(t is not None for t in alternative.finish.values()),
    )
