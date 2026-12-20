"""Closed-shift performance, pooled at the organization recorded when the plan was frozen."""

from datetime import date, datetime

from shift_calendar import credit
from shift_cycle import grade, progress_summary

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
    expected = (
        1
        if period == "shift"
        else ((end - start).days + 1) * (3 if duty == "all" else 1)
    )
    closed = sum(row["selected"] for row in trend)
    return dict(
        coverage=dict(expected=expected, closed=closed, complete=closed == expected),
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


def mechanic_records(data, q):
    """A history lookup describes exposure. It cannot qualify anyone for a shift."""
    include = scope(data["organization"], q)
    duty = q.get("duty", "all")
    if duty not in ("all", "on", "1", "2", "3"):
        raise ValueError("Invalid duty roster")
    known_sois = {j["soi"] for j in data["jobs"]} | data["completed"].keys()
    records = []
    for m in data["mechanics"]:
        if not include(m) or not all(
            m[x] == q[x] for x in ("bemsid", "team") if x in q
        ):
            continue
        if duty == "on" and not m["on_shift"]:
            continue
        if duty in ("1", "2", "3") and int(duty) not in m["shift_numbers"]:
            continue
        if "soi" in q:
            h = [r for r in m["history"] if r["soi"] == q["soi"]]
            m = {
                **m,
                "history": h,
                "soi_touches": h[0]["touches"]
                if h
                else 0
                if q["soi"] in known_sois
                else None,
            }
        records.append(m)
    return dict(
        revision=data["revision"],
        cutoff=data["cutoff"],
        policy=data["crew_policy"],
        labor_revision=data["frozen"]["labor_revision"],
        items=records,
    )


def scoped_progress(data, progress, q):
    """Return counts computed from exactly the rows in this organization's view."""
    include = scope(data["organization"], q)
    jobs = {j["soi"] for j in data["jobs"] if include(j)}
    rows = [r for r in progress["rows"] if include(r)]
    teams = {r["team"] for r in rows}
    return {
        **progress,
        "rows": rows,
        "summary": progress_summary(rows),
        "teams": [r for r in progress["teams"] if r["team"] in teams],
        "materials": [p for p in progress["materials"] if p["soi"] in jobs]
        if q.get("level", "fgi") != "fgi"
        else progress["materials"],
    }


def priority_records(data, q, progress=None):
    """Opening commitments and blockers, optionally with time-bounded observations."""
    include = scope(data["organization"], q)
    mode = q.get("view", "cutoff")
    if mode not in ("cutoff", "open", "attention"):
        raise ValueError("Invalid priority view")
    if progress is None and mode != "cutoff":
        raise ValueError("Supply elapsed minutes for provisional priorities")
    seen = {r["soi"]: r for r in progress["rows"]} if progress else {}
    items = []
    for j in data["jobs"]:
        if (
            not include(j)
            or j["status"] == "Forecast"
            or ("status" in q and q["status"] != j["status"])
        ):
            continue
        row = seen.get(j["soi"])
        if mode == "open" and row and row["state"] == "Confirmed":
            continue
        if mode == "attention" and (
            not row or row["state"] not in ("Blocked", "Overdue")
        ):
            continue
        items.append(j if progress is None else {**j, "observation": row})
    return dict(
        revision=data["revision"],
        cutoff=data["cutoff"],
        items=items,
        plan_id=data["frozen"]["id"],
        provisional=progress is not None,
        asof=progress["asof"] if progress else data["cutoff"],
        shift_number=data["frozen"]["shift_number"],
        credit_date=data["frozen"]["credit_date"],
    )
