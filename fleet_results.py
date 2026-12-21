"""Close the measured shift list against the next visible synthetic source.

This is a retrospective view. The snapshot selected in the workspace is
the evidence horizon. Nothing from its successor is available here.
"""

from datetime import datetime
from functools import lru_cache

from fleet_follow import opening
from fleet_intake import require
from fleet_source import SCENES, ZONE
from management import rollup, scope
from shift_calendar import credit
from shift_cycle import compare


# Measured crew assignments have team and shift, with no operational org
# hierarchy. Define a separate versioned synthetic reporting assumption.
# It has no effect on the hard roster, the score ledger or the frozen plan.
ORG_VERSION = "synthetic-team-rotation-v1"
UNITS = {"work": "Assembly", "qa": "Inspection"}
FILTERS = (
    "period",
    "opening",
    "date",
    "start",
    "end",
    "duty",
    "group",
    "level",
    "unit",
)


def organization(team, shift):
    require(team in UNITS and shift in (1, 2, 3), "Unmapped synthetic reporting unit")
    return dict(team=team, mbu=UNITS[team], superintendent=f"Position {shift}")


def reporting_units(rows):
    return {
        level: sorted({t[level] for t in rows})
        for level in ("team", "superintendent", "mbu")
    }


def tracker_scope(frozen, identity, *, level="fgi", unit="", team=""):
    """Apply the closed-results overlay to exactly one opening roster."""
    require(
        all(isinstance(x, str) for x in (level, unit, team)), "Invalid reporting unit"
    )
    if team:
        require(level == "fgi" and not unit, "Use one reporting filter")
        level, unit = "team", team
    when = datetime.fromisoformat(identity["cutoff"])
    actual = credit(when, ZONE)
    require(
        int(when.timestamp() // 60) == frozen.source.at
        and all(identity[k] == v for k, v in actual.items())
        and identity["plan_id"] == frozen.id,
        "Mismatched shift credit or opening plan",
    )
    require(
        all(a.superintendent is None and a.mbu is None for a in frozen.assignments),
        "Do not replace a captured organization with the demonstration hierarchy",
    )
    rows = [
        organization(name, actual["shift_number"])
        for name in sorted({a.team for a in frozen.assignments})
    ]
    applies = scope(rows, dict(level=level, unit=unit))
    members = {r["team"] for r in rows if applies(r)}
    return members, dict(
        organization_model=ORG_VERSION,
        units=reporting_units(rows),
        level=level,
        unit=unit,
    )


def reconcile(frozen, closing, receipt, when):
    actual = credit(datetime.fromisoformat(when), ZONE)
    require(
        int(datetime.fromisoformat(when).timestamp() // 60) == frozen.source.at,
        "Mismatched physical time",
    )
    result = compare(frozen, closing)
    require(
        isinstance(receipt, dict)
        and all(
            result[k] == receipt.get(k)
            for k in (
                "plan_id",
                "planned",
                "earned",
                "still_open",
                "unresolved",
                "score",
            )
        ),
        "Closing evidence differs from the published receipt",
    )
    rows = []
    for booked in result["teams"]:
        require(
            booked["superintendent"] is None and booked["mbu"] is None,
            "Do not replace a captured organization with the demonstration hierarchy",
        )
        rows.append(booked | organization(booked["team"], actual["shift_number"]))
    return rows, dict(
        **actual,
        at=result["start"],
        cutoff=when,
        plan_id=frozen.id,
        closing_source=closing.id,
    )


@lru_cache(maxsize=10)
def pair(replay, name):
    index = SCENES.index(name)
    require(index + 1 < len(SCENES), "No next snapshot to close this plan")
    after = SCENES[index + 1]
    row = replay.row(name)
    rows, summary = reconcile(
        opening(replay, name),
        opening(replay, after).source,
        replay.row(after)["closure"],
        row["cutoff"],
    )
    require(all(summary[k] == v for k, v in row["credit"].items()), "Credit mismatch")
    return rows, summary | dict(scene=name, closed_at=replay.row(after)["cutoff"])


def performance(replay, scene, **options):
    return summarize(replay, scene, {}, options)


def summarize(replay, scene, relief, query):
    """Pool approved relief by opening and team on copies of the verified ledger."""
    options = dict(query)
    identity = replay.identity(scene)
    require(
        not options.keys() - set(FILTERS)
        and all(type(v) is str for v in options.values()),
        "Unsupported result filter",
    )
    period = options.get("period", "shift")
    fields = {
        "shift": {"opening"},
        "day": {"date", "duty"},
        "range": {"start", "end", "duty"},
    }
    require(
        period in fields
        and not options.keys() - {"period", "group", "level", "unit"} - fields[period],
        "Use one credited shift, day or range",
    )
    history, trend = [], []
    for name in SCENES[: SCENES.index(scene)]:
        teams, stamp = pair(replay, name)
        for team in teams:
            minutes = relief.get((name, team["team"]), 0)
            history.append(team | {"E": team["E"] + minutes})
        trend.append(stamp)
    choices = reporting_units(history)
    base = identity | dict(
        organization_model=ORG_VERSION,
        units=choices,
        closed_through=trend[-1]["scene"] if trend else None,
    )
    if not trend:
        require(not options or options == {"period": "shift"}, "No closed shifts yet")
        return base | dict(results=None)
    if "opening" in options:
        ids = {r["scene"]: r["plan_id"] for r in trend}
        selected = options.pop("opening")
        require(selected in ids, "Choose a shift closed by this cutoff")
        options["plan_id"] = ids[selected]
    report = rollup(
        dict(
            trend=trend,
            history=history,
            organization=history,
            revision=identity["revision"],
            cutoff=identity["cutoff"],
        ),
        options,
    )
    # A partial-period observation is visible in the breakdown but is
    # never promoted as a complete shift, day or range score.
    report["score"] = (
        report["summary"]["score"] if report["coverage"]["complete"] else None
    )
    return base | dict(results=report)
