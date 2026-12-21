"""Read-only projection of the synthetic inspection exercise for leads and customers."""

from dataclasses import replace
from functools import lru_cache
import re

from demo_shifts import SHIFTS, SPAN, utc
from etrac import minute, stamp
from inspection_demo import (
    AIRCRAFT,
    OTHER,
    confirmed,
    families,
    history,
    materials,
    raw_case,
    snapshot,
)
from inspection_events import replay
from inspections import prepare, revision
from planner import solve
from shift_calendar import credit
from shift_cycle import Completion, compare, fingerprint, track
from verify import verify
import workforce


def when(at):
    return stamp(at) if at is not None else None


def counts(state):
    issued = len(state.tags)
    expected = state.spec.expected
    return dict(
        issued=issued,
        open=len(state.outstanding),
        resolved=sum(t.state == "resolved" for t in state.tags),
        cancelled=sum(t.state == "cancelled" for t in state.tags),
        estimated=state.remaining,
        released=max(0, expected - issued - state.remaining),
        excess=max(0, issued - expected),
        actual_minutes=state.actual_minutes,
        estimated_minutes=state.estimated_minutes,
    )


def balance(state):
    return dict(
        **counts(state),
        phase=state.phase,
        started=when(state.started),
        writeup=when(state.writeup),
        validated=when(state.validated),
        closed=when(state.closed),
        failures=state.failed,
        can_validate=state.can_validate,
    )


def totals(states):
    sheet = [counts(state) for state in states.values()]
    return {k: sum(x[k] for x in sheet) for k in sheet[0]}


@lru_cache(maxsize=4)
def contrast(index):
    """Remove only unissued workload in an isolated what-if at the opening cutoff."""
    case, plan, _ = snapshot(index)
    source, _ = raw_case(index)
    policy = tuple(replace(spec, expected=0) for spec in families())
    alternative = prepare(source, policy, history())
    other = solve(alternative, experience=workforce.history(alternative, records=()))
    verify(alternative, other)
    end, without = plan.finish[AIRCRAFT], other.finish[AIRCRAFT]
    return dict(
        release=when(end),
        without_estimates=when(without),
        delta_minutes=None if end is None or without is None else end - without,
        fleet_penalty=plan.total,
        without_estimates_penalty=other.total,
        delta_units=None
        if plan.total is None or other.total is None
        else plan.total - other.total,
        verified=True,
    )


def assignments(index, frozen, case, states, at, impacts):
    live = [c for c in confirmed(states) if c.finished > case.cutoff]
    # The competing aircraft has one independently confirmed job per shift.
    other_end = case.cutoff + 75
    if at >= other_end:
        live.append(Completion(f"OTHER-{index + 1:02}", OTHER, other_end, other_end))
    parents = {
        a.job: [e.parent for e in case.jobs[a.job].parents] for a in frozen.assignments
    }
    progress = track(frozen, at, live, [], impacts, parents)
    duties = []
    for duty in frozen.appointments:
        s = states[duty.assignment.job]
        event = s.started if duty.phase == "opening" else s.validated
        duties.append(dict(**duty.public(), observed=when(event)))
    return progress["rows"], duties


def details(key, opening, state, starts, phases, case, plan, committed):
    tags = []
    for t in state.tags:
        tags.append(
            dict(
                soi=t.key,
                issued=stamp(t.issued),
                ended=when(t.ended),
                state=t.state,
                team=t.work.team or t.work.roles[0],
                workers=len(t.work.roles),
                minutes=t.work.minutes * len(t.work.roles),
                committed=t.key in committed,
                known_at_cutoff=t.key in case.jobs,
                blocked_at_cutoff=plan.blocked.get(t.key),
                forecast_start=when(starts.get(t.key)),
            )
        )
    spec = state.spec
    return dict(
        aircraft=spec.link.aircraft,
        line_number=spec.link.line_number,
        soi=spec.link.soi,
        expected=spec.expected,
        minutes_per_estimate=spec.estimate.minutes * len(spec.estimate.roles),
        opening=balance(opening),
        current=balance(state),
        forecast_opening=when(phases.get((key, "opening"))),
        forecast_recheck=when(phases.get((key, "revalidation"))),
        forecast_close=when(starts[key] + case.jobs[key].minutes)
        if key in starts
        else None,
        tags=tags,
    )


def view(shift, elapsed=0):
    """Use only the original booking list and facts visible at the selected minute."""
    if shift not in SHIFTS or type(elapsed) is not int or not 0 <= elapsed < SPAN:
        raise ValueError(
            "Select an inspection shift and elapsed minute from 0 through 479"
        )
    index = SHIFTS.index(shift)
    case, plan, frozen = snapshot(index)
    previous = None
    if index:
        prev = snapshot(index - 1)[2]
        previous = compare(prev, frozen.source) | credit(utc(prev.source.at), case.zone)
    at = case.cutoff + elapsed
    policy, facts = families(), history()
    states = replay(policy, facts, at)
    census = case.inspections.balances
    impacts = materials(at)
    rows, duties = assignments(index, frozen, case, states, at, impacts)
    starts = {b.key: b.start for b in plan.work}
    phases = {
        (act.baseline, act.phase): starts[k]
        for k, act in case.inspections.activities.items()
        if act.phase != "estimate" and k in starts
    }
    committed = {a.job for a in frozen.assignments}
    observation = revision(policy, facts, at)
    return dict(
        synthetic=True,
        scenario="inspections",
        shift=shift,
        cutoff=stamp(case.cutoff),
        **credit(utc(case.cutoff), case.zone),
        plan_id=frozen.id,
        opening_revision=frozen.inspection_revision,
        revision=fingerprint([frozen.id, observation, impacts, rows, duties]),
        asof=stamp(at),
        provisional=bool(elapsed),
        opening=totals(census),
        current=totals(states),
        items=[
            details(k, census[k], s, starts, phases, case, plan, committed)
            for k, s in states.items()
        ],
        forecast=contrast(index).copy(),
        assignments=rows,
        appointments=duties,
        materials=impacts,
        previous=previous,
    )


def outlook(shift):
    """Allowlist the external view. Exclude tag IDs, staffing, estimates and economics."""
    d = view(shift)
    return dict(
        synthetic=True,
        revision=d["revision"],
        cutoff=d["cutoff"],
        credit_date=d["credit_date"],
        shift_number=d["shift_number"],
        items=[
            dict(
                aircraft=r["aircraft"],
                inspection=i,
                phase=r["opening"]["phase"],
                open=r["opening"]["open"],
                forecast_opening=r["forecast_opening"],
                forecast_recheck=r["forecast_recheck"],
                forecast_close=r["forecast_close"],
                validated=r["opening"]["validated"],
                closed=r["opening"]["closed"],
            )
            for i, r in enumerate(d["items"], 1)
        ],
    )


KEY = re.compile(r"\b(?:check-[a-z0-9]+|ci-\d+-[a-z0-9]+)\b", re.I)


def query(question, context, shift, progress):
    """Route CI questions only to this exercise and retain an exact, visible SOI."""
    match = KEY.search(question)
    general = re.search(
        r"\b(?:ci|customer inspections?|write-?up|revalidat(?:e|ion))\b", question, re.I
    )
    if not (match or general or KEY.fullmatch(context)):
        return None
    elapsed = 0
    if progress:
        elapsed = minute(progress["asof"]) - snapshot(SHIFTS.index(shift))[0].cutoff
    d = view(shift, elapsed)
    k = match[0].upper() if match else context if KEY.fullmatch(context) else ""
    if re.search(r"\b(?:all|overall|total|fleet)\b", question, re.I) and not match:
        k = ""
    links = []
    if not k:
        c = d["current"]
        text = (
            f"Across {len(d['items'])} synthetic inspections, {c['issued']} tags were written. "
            f"{c['open']} are open and {c['estimated']} estimates remain. "
            "Only an explicit write-up completion releases unused estimates. "
            "Address every open finding and pass revalidation before closing the baseline."
        )
        links = [r["soi"] for r in d["items"]]
    else:
        text = "No matching inspection or actual tag at this observation time."
        for r in d["items"]:
            tag = next((t for t in r["tags"] if t["soi"] == k), None)
            if k != r["soi"] and not tag:
                continue
            c = r["current"]
            links = [r["soi"]]
            text = (
                f"{r['soi']} · {c['phase']}. {c['issued']} written, {c['open']} open, "
                f"{c['estimated']} estimated, {c['released']} released. "
            )
            if tag:
                text += f"{k} is {tag['state']}. "
                links.append(k)
            if c["writeup"] is None:
                text += "Wait for explicit write-up completion. "
            elif c["open"]:
                text += "Address all open tags before revalidation. "
            elif c["can_validate"]:
                text += "Successful revalidation is required before closure. "
            elif not c["closed"]:
                text += "Closure requires a baseline completion event. "
            for p in d["materials"]:
                if p["soi"] in {t["soi"] for t in r["tags"]} and (
                    not tag or k == p["soi"]
                ):
                    links.append(p["soi"])
                    text += f"{p['soi']} · {p['part_number']} {p['status']}, ECD {p['ecd'] or 'unknown'}. "
            break
    return dict(
        answer=text.strip(),
        context=k,
        source="inspections",
        links=list(dict.fromkeys(links)),
        revision=d["revision"],
        asof=d["asof"],
    )
