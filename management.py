"""Closed-shift performance, pooled at the organization recorded when the plan was frozen."""

from datetime import date, datetime

from shift_calendar import credit
from shift_cycle import grade

LEVELS = ("fgi", "mbu", "superintendent", "team")


def scope(organization, q):
    level = q.get("level", "fgi")
    unit = q.get("unit", "")
    if (
        level not in LEVELS
        or (level == "fgi" and unit)
        or (level != "fgi" and unit not in {row[level] for row in organization})
    ):
        raise ValueError("Unknown organization or position")
    return lambda r: level == "fgi" or r[level] == unit


def aggregate(rows):
    def total(k):
        if not rows or any(r[k] is None for r in rows):
            return None
        return sum(r[k] for r in rows)

    result = {
        k: total(k)
        for k in ("B", "E", "P", "X", "S", "planned", "earned", "unresolved")
    }
    result["score"] = grade(rows)
    result["count"] = len({r["at"] for r in rows})
    result["gap"] = (
        (result["B"] - result["E"] - result["P"])
        if all(result[k] is not None for k in "BEP")
        else None
    )
    return result


def selected_close(data, c, q):
    applies = scope(data["organization"], q)
    c = {**c, **credit(datetime.fromisoformat(c["start"]), data["zone"])}
    if q.get("level", "fgi") == "fgi":
        return c
    teams = [r for r in c["teams"] if applies(r)]
    group = aggregate(teams)
    outcomes = [r for r in c["outcomes"] if applies(r)]
    return {
        **c,
        "outcomes": outcomes,
        "teams": teams,
        "planned": len(outcomes),
        "earned": sum(r["state"] == "Completed" for r in outcomes),
        "still_open": sum(r["state"] == "Still open" for r in outcomes),
        "unresolved": sum(r["state"] == "Unresolved" for r in outcomes),
        "score": group["score"],
        "planned_minutes": sum(r["minutes"] for r in outcomes),
        "earned_minutes": sum(
            r["minutes"] for r in outcomes if r["state"] == "Completed"
        ),
        "level": q["level"],
        "unit": q["unit"],
        "unplanned": None,
        "new_open": None,
    }


def rollup(data, q):
    applies = scope(data["organization"], q)
    period = q.get("period", "shift")
    duty = q.get("duty", "all")
    group = q.get("group", "team")
    if (
        period not in ("shift", "day", "range")
        or duty not in ("all", "1", "2", "3")
        or group not in LEVELS[1:]
    ):
        raise ValueError("Invalid reporting period, shift type or grouping")
    choices = data["trend"]
    ident = q.get("plan_id", choices[-1]["plan_id"])
    if period == "shift" and ident not in {r["plan_id"] for r in choices}:
        raise ValueError("Select a closed shift in this view")

    def day(value):
        parsed = date.fromisoformat(value)
        if value != parsed.isoformat():
            raise ValueError("Use YYYY-MM-DD")
        return parsed

    # The credit date is independent of the cutoff used to evaluate scheduling scope.
    today = day(choices[-1]["credit_date"])
    if period == "day":
        start = end = day(q["date"]) if "date" in q else today
    elif period == "range":
        if "start" not in q or "end" not in q:
            raise ValueError("Select both start and end dates")
        start, end = day(q["start"]), day(q["end"])
        if end < start:
            raise ValueError("End date precedes start date")
    eligible = []
    trend = []
    for shift in choices:
        at = day(shift["credit_date"])
        kind = str(shift["shift_number"])
        rows = [r for r in data["history"] if r["at"] == shift["at"] and applies(r)]
        active = (
            shift["plan_id"] == ident
            if period == "shift"
            else start <= at <= end and duty in ("all", kind)
        )
        trend.append({**shift, "kind": kind, "selected": active, **aggregate(rows)})
        if active:
            eligible.extend(rows)
    groups = [
        dict(name=name, **aggregate([r for r in eligible if r[group] == name]))
        for name in sorted({r[group] for r in eligible})
    ]
    return dict(
        revision=data["revision"],
        cutoff=data["cutoff"],
        period=period,
        duty=duty if period != "shift" else "all",
        group=group,
        level=q.get("level", "fgi"),
        unit=q.get("unit", ""),
        trend=trend,
        groups=groups,
        summary=aggregate(eligible),
        first=choices[0]["credit_date"],
        last=today.isoformat(),
    )
