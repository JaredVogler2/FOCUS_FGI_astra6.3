"""Deterministic, synthetic read models for the FGI workspace."""

import json
from collections import defaultdict
from dataclasses import asdict, replace
from datetime import datetime
from hashlib import sha256

import etrac
import workforce
from demo_shifts import SHIFTS, SPAN, START, TEAMS, bundle, incoming, reports, utc
from demo_shifts import fixture as fixture
from planner import solve
from shift_calendar import credit
from shift_cycle import freeze, track
from shift_cycle import grade as grade
from verify import verify

SOURCES = {
    "calendar": "Site-local shift credit • 22:00 third shift belongs to the following day. Physical time controls 744 entry.",
    "scope": "Synthetic event ledger • scheduled 744, open work and active holds",
    "plan": "FGI solve + independent verification • named next-shift assignments",
    "forecast": "Verified finite-horizon simulation • conditional on unchanged facts",
    "materials": "Synthetic ETRAC history • line number, SOI (job), part and ECD. Only confirmed receipts release work.",
    "performance": "Original frozen assignments reconciled with the next source cutoff • standard person-minutes",
    "labor": "Synthetic posted clock transactions • unique mechanic ID and SOI • exposure only",
    "feedback": "Local review log • reported exceptions and dispositions, never an approved network edit",
    "intrashift": "Read-only observation replay • verified evidence and self-reports remain separate",
    "policy": "Synthetic escalation rates in units per hour of additional late time • final release milestone",
}


def stamp(t):
    return etrac.stamp(t) if t is not None else None


def snapshot(
    case=None, labels=None, shortages=None, *, shift="day", archive=None, clocks=None
):
    original = case
    clocks = tuple(workforce.clocks()) if clocks is None else tuple(clocks)
    initial, titles, materials, plan, sequence = bundle(shift, clocks)
    labor = workforce.history(case or initial, records=clocks)
    if original is None:
        case, labels, shortages = initial, titles, materials
    else:
        if case.cutoff != initial.cutoff:
            raise ValueError("wrong synthetic date")
        plan = solve(case, experience=labor)

        sequence[-1] = freeze(
            case,
            plan,
            case.cutoff + SPAN,
            materials=shortages,
            lines=etrac.demo_index(),
            organization=workforce.ORG,
            labor=workforce.revision(labor),
        )
    shortages = [dict(p) for p in shortages or []]
    verify(case, plan)
    if archive is not None:
        sequence = archive.record(sequence)
    closes = reports(sequence)
    for close in closes:
        close.update(credit(datetime.fromisoformat(close["start"]), case.zone))
    baseline = sequence[-1]
    if workforce.revision(labor) != baseline.labor:
        raise ValueError("clock history differs from the frozen assignment evidence")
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
    index = etrac.demo_index()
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
                **(asdict(index[k]) if k in index else {}),
                **workforce.department(j.team or j.roles[0]),
                qualifications=j.requirements,
                choice=plan.crew_choices.get(k),
                bemsids=plan.crew_choices[k]["bemsids"]
                if k in plan.crew_choices
                else [],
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
        p["scenario"] = receipt_impact(case, plan, p, labor)
    ledger = [
        next(r for r in close["teams"] if r["team"] == team)
        for close in closes
        for team in TEAMS
    ]
    data = dict(
        cutoff=stamp(case.cutoff),
        jobs=jobs,
        mechanics=workforce.directory(case, plan, labels, labor),
        organization=[workforce.department(team) for team in TEAMS],
        crew_policy=dict(
            critical_minutes=workforce.POLICY.critical_minutes,
            pools=sorted(workforce.POLICY.pools),
            changed=sum(r["changed"] for r in plan.crew_choices.values()),
        ),
        fleet=fleet,
        parts=shortages or [],
        history=ledger,
        shift=shift,
        shifts=SHIFTS,
        span=SPAN,
        zone=case.zone,
        schedule={
            key: dict(
                start=stamp(START + i * SPAN),
                **credit(utc(START + i * SPAN), case.zone),
            )
            for i, key in enumerate(SHIFTS)
        },
        frozen=baseline.public() | credit(utc(case.cutoff), case.zone),
        etracs=etrac.current(case.cutoff, history=True),
        completed={
            k: stamp(anchor[1]) for k, anchor in case.completed.items() if k in index
        },
        last_close=closes[-1],
        trend=[
            dict(
                at=r["start"],
                score=r["score"],
                plan_id=r["plan_id"],
                shift_number=r["shift_number"],
                credit_date=r["credit_date"],
            )
            for r in closes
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


def receipt_impact(c, baseline, part, labor=None):
    """Verified scenario with one additional receipt and the same protected slots."""
    proposed = replace(c, receipts=c.receipts | {part["id"]})
    alternative = solve(proposed, experience=labor or workforce.history(proposed))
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


def observe(data, frozen, elapsed, handoffs=()):
    """Bound all projections to the same clock, verified plan, and evidence cutoff."""
    start = frozen.source.at
    if type(elapsed) is not int or not 0 <= elapsed < frozen.until - start:
        raise ValueError("Outside shift")
    if data["frozen"]["id"] != frozen.id:
        raise ValueError("Tracker and dispatch must share a baseline")
    now = start + elapsed
    materials = etrac.current(now, history=True)
    progress = track(
        frozen,
        now,
        incoming(start),
        [r for r in handoffs if r["elapsed"] <= elapsed],
        materials,
        {j["id"]: j["parents"] for j in data["jobs"]},
    )
    return {
        **progress,
        "revision": data["revision"],
        "materials": materials,
        **credit(utc(start), data["zone"]),
    }
