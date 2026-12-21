"""Attribute open work to the reporting hierarchy at an Eastern planning cutoff.

This is a presentation projection. It never changes the eligible fleet, the
frozen dispatch or the verified schedule. Future and unplaced SOIs belong to
the task team at cutoff. They are not credited as work by a future shift.
"""

from collections import Counter
from copy import deepcopy
from dataclasses import replace
from functools import lru_cache
import json

from fleet_crew import metrics
from fleet_follow import context
from fleet_intake import require
from fleet_results import ORG_VERSION, UNITS, organization, reporting_units
from forward_impact import routes
from management import scope


def directory(identity):
    """The test roster deliberately has one shared position per shift."""
    rows = [organization(t, identity["shift_number"]) for t in sorted(UNITS)]
    return dict(organization_model=ORG_VERSION, units=reporting_units(rows), paths=rows)


def select(replay, scene, level, unit, *, view=None):
    if level is None and unit == "":
        return None, None
    require(isinstance(level, str) and isinstance(unit, str), "Choose one organization")
    org = directory(replay.identity(scene))
    chosen = scope(org["paths"], dict(level=level, unit=unit))
    members = frozenset(r["team"] for r in org["paths"] if chosen(r))
    keys, report = (
        view.groups[members]
        if view and members in view.groups
        else _group(replay, scene, members)
    )
    return keys, deepcopy(report) | dict(
        organization_model=ORG_VERSION, level=level, unit=unit
    )


def _check_crew(ctx, choices):
    # The verified crew log also contains opening and revalidation duties.
    # Those are separate from SOIs, even when both have the same baseline.
    jobs = ctx.case.jobs
    appointments = Counter()
    for key in choices.keys() - ctx.commitments:
        phase = ctx.case.inspections.activities[key]
        appointments[phase.baseline, phase.phase, jobs[key].team] += 1
    require(
        appointments
        == Counter(
            (a.assignment.job, a.phase, a.assignment.team)
            for a in ctx.frozen.appointments
        ),
        "Crew log and inspection roster disagree",
    )
    require(
        ctx.commitments <= choices.keys()
        and all(jobs[a.job].team == a.team for a in ctx.frozen.assignments),
        "Committed SOI outside opening team",
    )
    require(
        all(
            a.mbu is None and a.superintendent is None
            for a in (
                *ctx.frozen.assignments,
                *(x.assignment for x in ctx.frozen.appointments),
            )
        ),
        "Do not overwrite a captured opening organization",
    )


@lru_cache(maxsize=4)
def _group(replay, scene, members):
    ctx = context(replay, scene)
    row = replay.row(scene)
    jobs = ctx.case.jobs
    info = row.get("availability", {})
    records = replay._items(scene)
    eligible = {r.aircraft for r in ctx.case.rows if r.status == "in_scope"}
    source = dict(ctx.frozen.source.open_work)
    real = {k for k, a in source.items() if a in eligible}
    require(
        len(real) == len(records)
        and {x["job"] for x in records} == real
        and all(
            jobs[k].aircraft == source[k] and ctx.case.is_operation(k) for k in real
        ),
        "Forecast does not cover exactly the eligible SOIs",
    )
    choices = json.loads(replay.artifact(scene, "crew.json"))
    _check_crew(ctx, choices)
    require(
        all(jobs[k].team in UNITS for k in real | choices.keys()),
        "Unmapped synthetic reporting team",
    )
    require(
        metrics(replace(ctx.plan, crew_choices=choices)) == row["crew"],
        "Crew metrics differ from shift evidence",
    )
    selected = frozenset(k for k in real if jobs[k].team in members)
    seats = {k: v for k, v in choices.items() if jobs[k].team in members}
    by_aircraft = Counter(source[k] for k in selected)
    conditional = Counter(source[k] for k in selected & ctx.conditional)
    require(set(by_aircraft) <= eligible, "Organization outside eligible fleet")
    blocks = Counter(
        x["reason"] for x in records if x["job"] in selected and x["reason"]
    )
    committed = [a for a in ctx.frozen.assignments if a.job in selected]
    protected = sum(a.protected for a in committed)
    require(
        sum(a.protected for a in ctx.frozen.assignments) == row["protected"],
        "Protected assignment count differs from shift evidence",
    )
    links = {}
    for part in info.get("parts", ()):
        # A material owner can be outside the selected team. Trace before filtering.
        related = routes(ctx, part["soi"]).keys() & real
        require(
            len(related) == part["successors"] + 1,
            "Part dependency count differs from the verified forecast",
        )
        if relevant := len(related & selected):
            links[part["impact"]] = relevant
    holds = {}
    for hold in info.get("holds", ()):
        plane = hold["aircraft"]
        if by_aircraft[plane]:
            require(
                by_aircraft[plane] <= hold["affected"],
                "More scoped than verified jobs on hold",
            )
            holds[plane] = by_aircraft[plane]
    rework = sum(jobs[k].rework for k in selected)
    return selected, dict(
        open=len(selected),
        baseline=len(selected) - rework,
        rework=rework,
        next_shift=len(committed),
        protected=protected,
        appointments=sum(x.assignment.team in members for x in ctx.frozen.appointments),
        blocked=dict(blocks),
        aircraft=dict(by_aircraft),
        conditional_by_aircraft=dict(conditional),
        conditional_sois=sum(conditional.values()),
        parts=links,
        holds=holds,
        crew=metrics(replace(ctx.plan, crew_choices=seats)),
    )
