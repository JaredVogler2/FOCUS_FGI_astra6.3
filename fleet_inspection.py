"""Read-only customer inspection lookahead for a single measured fleet opening.

Rehydrate only the synthetic inspection balances omitted from the compact
graph. Use the original as-of event reducer and check its revision against
both dispatch and the normalized graph. A projected time cannot establish
that a visit is committed, a finding is resolved or a write-up is complete.
"""

from collections import defaultdict
from dataclasses import replace

from etrac import stamp
from fleet_follow import context
from fleet_intake import inspections, require
from fleet_organization import directory
from fleet_release import CHECKS, verified_read
from fleet_source import SUITES, supplements
from management import scope
from model import Case
from workload import digest, encode


def balances(model, scene, ctx):
    facts = supplements(SUITES[model.suite])
    graph = ctx.case
    require(
        digest(encode(facts)) == model.row(scene)["inputs"]["assumptions"],
        "Inspection source changed",
    )
    # This synthetic mapping is part of the benchmark adapter. Never infer
    # aircraft or events from an SOI prefix in a private integration.
    rows = [
        replace(row, open_jobs=tuple(k for k in row.open_jobs if k in CHECKS))
        for row in graph.rows
        if any(k in CHECKS for k in row.open_jobs)
    ]
    require(
        {k for row in rows for k in row.open_jobs} == CHECKS.keys(),
        "Missing synthetic inspection baseline",
    )
    jobs = {
        key: replace(
            graph.jobs[key],
            parents=tuple(
                e
                for e in graph.jobs[key].parents
                if e.parent not in graph.inspections.activities
            ),
        )
        for key in CHECKS
    }
    source = Case(tuple(rows), jobs, (), graph.cutoff, graph.zone, {})
    snapshot = inspections(source, facts["inspection_events"])
    ledger = snapshot.inspections
    require(
        ledger.revision == ctx.frozen.inspection_revision == graph.inspections.revision
        and ledger.activities == graph.inspections.activities
        and all(job == graph.jobs.get(k) for k, job in snapshot.jobs.items()),
        "Inspection events, graph and frozen plan differ",
    )
    return ledger


def instant(value):
    return stamp(value) if value is not None else None


def visits(ctx, ledger):
    """Only the frozen appointments authorize marking a time as firm."""
    appointments = {
        (item.assignment.job, item.phase): item for item in ctx.frozen.appointments
    }
    require(len(appointments) == len(ctx.frozen.appointments), "Duplicate visit")
    phases = defaultdict(dict)
    estimates = defaultdict(list)
    for key, activity in ledger.activities.items():
        base, phase = activity.baseline, activity.phase
        if phase == "estimate":
            estimates[base].append(key)
            continue
        require(
            phase in ("opening", "revalidation") and phase not in phases[base],
            "Unrecognized or repeated inspection visit",
        )
        phases[base][phase] = key

    def window(base, phase, observed):
        key = phases[base].get(phase)
        entry = appointments.pop((base, phase), None)
        if observed is not None:
            require(key is None and entry is None, "Recorded visit still planned")
            return dict(status="recorded", at=stamp(observed), end=None, crew=[])
        if key is None:
            require(
                entry is None and ledger.balances[base].closed is not None,
                "Missing inspection visit",
            )
        booking = ctx.bookings.get(key)
        if not booking:
            require(entry is None, "Unscheduled frozen visit")
            return dict(status="unscheduled", at=None, end=None, crew=[])
        job = ctx.case.jobs[key]
        start, end = booking.start, booking.start + job.minutes
        due = ctx.frozen.source.at <= start < ctx.frozen.until
        firm = due and key not in ledger.deferred and key not in ctx.conditional
        require(firm == (entry is not None), "Missing or premature firm visit")
        crew = []
        if entry:
            assigned = entry.assignment
            link = ledger.balances[base].spec.link
            require(
                entry.soi == link.soi
                and assigned.aircraft == link.aircraft
                and assigned.line_number == link.line_number
                and assigned.source_soi == link.soi
                and bool(assigned.crew)
                and len(set(assigned.bemsids)) == len(assigned.crew)
                and all(assigned.bemsids)
                and (assigned.start, assigned.end, assigned.crew, assigned.team)
                == (start, end, booking.crew, job.team)
                and (phase == "opening" or ledger.balances[base].can_validate),
                "Customer appointment differs from approved assignment",
            )
            crew = list(assigned.bemsids)
        return dict(
            status="firm" if firm else "forecast",
            at=stamp(start),
            end=stamp(end),
            crew=crew,
        )

    result = []
    for key, state in ledger.balances.items():
        spec = state.spec
        link = spec.link
        require(
            (link.soi, link.line_number) == CHECKS[key]
            and len(estimates[key]) == state.remaining
            and not any(k in ctx.commitments for k in estimates[key]),
            "Unmatched baseline or reserve",
        )
        if state.closed is None and state.validated is None:
            require(key not in ctx.commitments, "Unvalidated baseline was dispatched")
        findings = []
        for tag in state.tags:
            placed = ctx.bookings.get(tag.key)
            if tag.state == "resolved":
                require(
                    ctx.case.completed.get(tag.key, (None, None))[1] == tag.ended,
                    "Missing resolution evidence",
                )
            require(
                tag.state == "open" or (not placed and tag.key not in ctx.commitments),
                "Closed CI tag was scheduled again",
            )
            findings.append(
                dict(
                    job=tag.key,
                    state=tag.state,
                    issued=stamp(tag.issued),
                    resolved=instant(tag.ended),
                    scheduled=instant(placed.start if placed else None),
                    committed=tag.key in ctx.commitments,
                )
            )
        finish = ctx.bookings.get(key)
        result.append(
            dict(
                key=key,
                soi=link.soi,
                line=link.line_number,
                aircraft=link.aircraft,
                team=ctx.case.jobs[key].team,
                inspection_team=spec.opening.team,
                phase=state.phase,
                expected=spec.expected,
                remaining=state.remaining,
                reserve_minutes=state.estimated_minutes,
                outstanding=len(state.outstanding),
                open_minutes=state.actual_minutes,
                findings=findings,
                writeup=instant(state.writeup),
                can_validate=state.can_validate,
                opening=window(key, "opening", state.started),
                revalidation=window(key, "revalidation", state.validated),
                baseline_finish=instant(
                    finish.start + ctx.case.jobs[key].minutes if finish else None
                ),
                closed=instant(state.closed),
            )
        )
    require(not appointments, "Unmatched frozen inspection appointment")
    return sorted(result, key=lambda x: (x["aircraft"], x["soi"]))


def customer(identity, rows):
    """Allowlist only a synthetic aircraft label, visit sequence and windows."""

    def public(visit):
        return dict(status=visit["status"], at=visit["at"], end=visit["end"])

    return dict(
        synthetic=True,
        timeline="outlook" if "availability_revision" in identity else "economics",
        cutoff=identity["cutoff"],
        scene=identity["scene"],
        visits=[
            dict(
                aircraft=item["aircraft"],
                number=int(item["soi"].split("-")[1]),
                opening=public(item["opening"]),
                revalidation=public(item["revalidation"]),
            )
            for item in rows
        ],
    )


def lookahead(model, scene, *, public=False, level="fgi", unit=""):
    identity = model.identity(scene)
    require(
        isinstance(level, str) and isinstance(unit, str), "Invalid inspection scope"
    )
    paths = directory(identity)["paths"]
    applies = scope(paths, dict(level=level, unit=unit))

    def verified_items():
        ctx = context(model, scene)
        return visits(ctx, balances(model, scene, ctx))

    items = verified_read(verified_items)
    if public:
        require(
            level == "fgi" and not unit, "Customer visits have no internal unit filter"
        )
        return customer(identity, items)
    # Scope by the team owning either side of a check at the opening.
    teams = {p["team"] for p in paths if applies(p)}
    selected = [
        item
        for item in items
        if teams.intersection([item["team"], item["inspection_team"]])
    ]
    return identity | dict(level=level, unit=unit, checks=selected)


def select_checks(
    model, scene, *, aircraft="", line="", soi="", key="", level="fgi", unit=""
):
    """Filter by exact identifiers. An SOI can occur on more than one line."""
    doc = lookahead(model, scene, level=level, unit=unit)
    doc["checks"] = [
        c
        for c in doc["checks"]
        if (not aircraft or c["aircraft"] == aircraft.upper())
        and (not line or c["line"] == line)
        and (not soi or c["soi"] == soi.upper())
        and (
            not key
            or c["key"] == key.upper()
            or any(t["job"] == key.upper() for t in c["findings"])
        )
    ]
    return doc


def explain(model, scene, question):
    """A read of one opening. Report a repeated SOI without choosing its line."""
    import re
    from forward_explain import local

    def value(pattern):
        matches = set(re.findall(pattern, question.upper()))
        require(len(matches) <= 1, "Choose one inspection or job at a time")
        return next(iter(matches), "")

    aircraft = value(r"\b(A[0-9]+)\b")
    line = value(r"\bLINE(?: NUMBER)?[ #:-]*(\d+)\b")
    soi = value(r"\b(CHECK-\d+)\b")
    key = value(r"\b(A[0-9]+-(?:CI-)?[0-9]+)\b")
    rows = select_checks(model, scene, aircraft=aircraft, line=line, soi=soi, key=key)[
        "checks"
    ]
    if not rows:
        return (
            "No matching inspection on file at this cutoff. Check the aircraft, line and exact SOI or tag.",
            [],
            [],
        )
    planes = sorted({x["aircraft"] for x in rows})

    def describe(v):
        if v["status"] == "unscheduled":
            return "no scheduled window"
        if v["status"] == "recorded":
            return f"recorded {local(v['at'])}"
        mode = "on the shift board" if v["status"] == "firm" else "forecast only"
        return f"{mode} from {local(v['at'])} to {local(v['end'])}"

    if len(rows) > 1:
        if soi:
            return (
                f"{soi} occurs on multiple lines. Choose one of "
                + ", ".join(f"{x['aircraft']} line {x['line']}" for x in rows)
                + ".",
                planes,
                [x["key"] for x in rows],
            )
        total = sum(x["expected"] for x in rows)
        count = sum(len(x["findings"]) for x in rows)
        reserve = sum(x["remaining"] for x in rows)
        outstanding = sum(x["outstanding"] for x in rows)
        visits = [v for x in rows for v in (x["opening"], x["revalidation"])]
        firm = sum(v["status"] == "firm" for v in visits)
        active = [x for x in rows if x["opening"]["status"] == "recorded"]
        text = (
            f"{len(rows)} baseline inspections with an original allowance of {total} findings. "
            f"{count} issued, {outstanding} open, {reserve} reserved. "
            f"{firm} visits on the shift board. Future windows may move. "
            "An explicit write-up completion releases unused estimates. Revalidation also requires every open finding to clear."
        )
        return text, planes, [x["key"] for x in active[:3]]

    row = rows[0]
    text = (
        f"{row['aircraft']} line {row['line']} · {row['soi']} · {row['phase']}. "
        f"{len(row['findings'])} issued, {row['outstanding']} open, {row['remaining']} reserved. "
        f"Initial inspection {describe(row['opening'])}. "
    )
    if row["writeup"]:
        text += f"Write-up completed {local(row['writeup'])}. "
    else:
        text += "Waiting for explicit write-up completion. "
    text += f"Revalidation {describe(row['revalidation'])}. "
    if row["revalidation"]["status"] == "recorded":
        text += (
            "Baseline complete. "
            if row["closed"]
            else "Baseline completion remains separate. "
        )
    elif row["can_validate"]:
        text += "Eligible for revalidation. "
    else:
        text += "Revalidation is not yet eligible. "
    jobs = [row["key"]]
    if key and key != row["key"]:
        tag = next(t for t in row["findings"] if t["job"] == key)
        text += f"{key} {tag['state']}, issued {local(tag['issued'])}. "
        if tag["resolved"]:
            text += f"Closed {local(tag['resolved'])}."
        else:
            jobs.append(key)
            if tag["scheduled"]:
                label = "On shift board" if tag["committed"] else "Forecast only"
                text += f"{label} at {local(tag['scheduled'])}."
            else:
                text += "No scheduled window."
    else:
        jobs.extend(t["job"] for t in row["findings"] if t["state"] == "open")
    return text.strip(), planes, jobs[:4]
