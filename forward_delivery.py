"""Deliver the firm board and a separate ECD-based through-completion schedule."""

from collections import Counter
from dataclasses import asdict
from html import escape
import json
from time import perf_counter

from benchmark import capture_reference, restore, serialize
from etrac import stamp
from fleet_board import render
from fleet_bound import lower_bound
from fleet_crew import metrics
from fleet_cycle import (
    CYCLE_BUDGET,
    Previous,
    check_display,
    commitments,
    forecast_summary,
    origin,
    paired_observations,
    stage,
    transition,
)
from fleet_intake import require
from fleet_source import CAL, ZONE
from forward_projection import propagate
from forward_solver import solve
from forward_source import continuation, identity, read
from forward_supply import local
from forward_verify import audit_projection
from refresh import Store
from shift_calendar import credit
from shift_cycle import restore as thaw
from verify import verify_board
from workload import digest, encode


def evidence(checked):
    """Part and hold dates, slot assignments and non-additive downstream counts."""
    view = checked.projection
    c = view.physical
    planned = checked.forecast
    booked = {b.key: b.start for b in planned.work}
    real = {k for k in checked.conditional if c.is_operation(k)}
    notes = []
    for p in view.parts:
        k = p.soi
        children = propagate(c, [k]) - {k}
        notes.append(
            dict(
                **asdict(p),
                aircraft=c.jobs[k].aircraft,
                used_at=stamp(p.used) if p.used is not None else None,
                scheduled=stamp(booked[k]) if k in booked else None,
                restricted=p.restricted,
                successors=sum(c.is_operation(x) for x in children),
                contingent=sum(x in real for x in children),
            )
        )
    holds = []
    for h in view.holds:
        ready = [
            t
            for k, t in booked.items()
            if c.jobs[k].aircraft == h.aircraft and c.is_operation(k)
        ]
        holds.append(
            dict(
                aircraft=h.aircraft,
                hold=h.hold,
                recorded_at=stamp(h.recorded),
                estimate=stamp(h.estimated) if h.estimated is not None else None,
                scheduled=stamp(min(ready)) if ready else None,
                affected=len(ready),
            )
        )
    return dict(
        parts=notes,
        holds=holds,
        conditional_by_aircraft=dict(Counter(c.jobs[k].aircraft for k in real)),
        conditional_sois=len(real),
        conditional_activities=len(checked.conditional) - len(real),
        standby=sorted(k for k in real if booked[k] < c.cutoff + CAL.value),
        restricted_now=dict(Counter(checked.firm.blocked[k] for k in real)),
        conditional_id=digest(encode(sorted(checked.conditional))),
    )


def board(checked, frozen):
    """Make the scope of the availability check explicit on the shift board."""
    c = checked.projection.physical
    original = render(c, checked.firm, frozen)
    extra = []
    for p in checked.projection.parts:
        if p.capped:
            scheduled = local(p.used, c.zone).strftime("%b %d, %Y %H:%M %Z")
            extra.append(
                f"<p>{escape(p.soi)} · ECD {escape(p.ecd)} · 3-week cap used {scheduled} in the forecast only.</p>"
            )
    n = sum(c.is_operation(k) for k in checked.conditional)
    statement = (
        f"<p><b>{n:,} SOIs depend on a future arrival or clearance.</b> "
        "They are in the separate forecast and cannot be dispatched from this board.</p>"
        if n
        else ""
    )
    banner = statement + "".join(extra) + "<p><b>Availability at cutoff</b></p>"
    mark = b'<div class="context">'
    require(original.count(mark) == 1, "Missing physical status section")
    return original.replace(mark, mark + banner.encode())


def publish(outcome, source, out, probe, elapsed):
    checked = outcome.checked
    require(
        checked.complete, "Cannot publish an incomplete through-completion schedule"
    )
    view = checked.projection
    data = serialize(checked.forecast)
    frozen = capture_reference(
        view.physical,
        checked.firm,
        CAL.value,
        source["normalized"],
        source["assumptions"],
    )
    dispatch = stage(out, "dispatch.json", encode(frozen.payload()))
    detail = stage(out, "crew.json", encode(checked.forecast.crew_choices))
    html = board(checked, frozen)
    pending = stage(out, "lead.html", html)
    cells = verify_board(
        view.physical, checked.firm, pending.read_bytes(), three_shift=True
    )
    require(
        len(cells) == len(frozen.assignments) + len(frozen.appointments)
        and frozen.id.encode() in html
        and thaw(dispatch.read_bytes()) == frozen,
        "Unmatched conditional board",
    )
    staged = elapsed()
    check_display(probe, pending, "desktop", cells)
    desktop = elapsed()
    check_display(probe, pending, "phone", cells)
    require(
        pending.read_bytes() == html and thaw(dispatch.read_bytes()) == frozen,
        "Firm board changed during display",
    )
    dispatch.replace(out / "dispatch.json")
    detail.replace(out / "crew.json")
    pending.replace(out / "lead.html")
    ready = elapsed()
    forecast = stage(out, "forecast.json", data)
    audit_projection(view, restore(forecast.read_bytes()), checked.firm)
    report = evidence(checked)
    note = stage(out, "availability.json", encode(report))
    require(json.loads(note.read_bytes()) == report, "Availability report changed")
    note.replace(out / "availability.json")
    forecast.replace(out / "forecast.json")
    finished = elapsed()
    return (
        frozen,
        ready,
        dict(
            plan_id=frozen.id,
            board=digest(html),
            forecast=digest(data),
            availability=report,
            availability_id=digest(encode(report)),
            crew_id=digest(encode(checked.forecast.crew_choices)),
            cells=digest(encode(cells)),
            display_rows=len(cells),
            staged_s=round(staged, 5),
            desktop_s=round(desktop, 5),
            board_s=round(ready, 5),
            forecast_s=round(finished, 5),
        ),
    )


def cycle(
    root,
    out,
    store,
    scene,
    method,
    mode,
    source,
    previous,
    probe,
    *,
    cutoff_clock=None,
    budget=CYCLE_BUDGET,
):
    pull = perf_counter()
    start = origin(pull, pull if cutoff_clock is None else cutoff_clock)

    def elapsed():
        return perf_counter() - start

    ordinary = scene not in ("initial", "recovery")
    sample = read(root, store, scene, source, mode)
    facts = sample.report.copy()
    rebuilt = None
    if facts["fallback"]:
        control = read(root, Store(CAL, zone=ZONE), scene, source, "full")
        require(
            control.view == sample.view
            and control.report["normalized"] == facts["normalized"],
            "Different forward inputs after fallback",
        )
        rebuilt = facts["normalized"]
        del control
    fetched = elapsed()
    result = solve(
        sample.view,
        method,
        calendars=continuation(sample, scene),
        evidence=sample.evidence,
        deadline=budget.search_until(start),
    )
    checked = result.checked
    solution = result.economic
    view = checked.projection
    if sample.view is not view:
        facts["normalized"] = identity(view, sample.evidence)
    plan = checked.forecast
    c = view.expected
    observations = paired_observations(c, plan)
    verified = elapsed()
    out.mkdir(parents=True, exist_ok=False)
    if not checked.complete:
        (out / "incomplete.json").write_bytes(
            encode(
                dict(
                    conclusion=result.conclusion,
                    blocked=plan.blocked,
                    attempts=[asdict(x) for x in result.attempts],
                )
            )
        )
        raise ValueError("No complete verified schedule")
    frozen, ready, receipt = publish(result, facts, out, probe, elapsed)
    work, duties, _, _ = commitments(view.physical, checked.firm)
    in_window, tentative_duties, projection, visits = commitments(c, plan)
    delta = transition(previous, frozen, work, duties)
    when = local(c.cutoff, c.zone)
    receipt.update(
        scene=scene,
        method=method,
        ordinary=ordinary,
        inputs=facts,
        fallback_verified=rebuilt,
        cutoff=when.isoformat(timespec="minutes"),
        credit=credit(when, c.zone),
        pre_pull_s=round(pull - start, 6),
        pull_s=round(fetched, 5),
        incumbent_s=round(result.incumbent_at - start, 5),
        solve_s=round(result.solved_at - start, 5),
        crew_s=round(result.crew_at - start, 5),
        witness_s=round(verified, 5),
        within_900s=ready <= budget.limit_s if ordinary else None,
        verified=True,
        selected=solution.selected,
        status=solution.status,
        label=solution.label,
        conclusion=result.conclusion,
        attempts=[asdict(x) for x in result.attempts],
        bound=asdict(lower_bound(c, plan)),
        trials=[asdict(t) for t in solution.trials],
        training_witnesses=result.opportunities,
        observations=observations,
        crew=metrics(plan),
        projected_in_window=len(in_window),
        projected_appointments=len(tentative_duties),
        next_shift=len(work),
        appointments=len(duties),
        protected=sum(b in c.locks for b in work),
        projection=len(projection),
        projected_duties=len(visits),
        preferences_preserved=(
            solution.plan.finish == plan.finish
            and solution.plan.penalties == plan.penalties
            and [(b.key, b.start) for b in solution.plan.work]
            == [(b.key, b.start) for b in plan.work]
        ),
        **delta,
        **forecast_summary(c, plan),
    )
    return receipt, Previous(frozen, projection, visits), plan, work
