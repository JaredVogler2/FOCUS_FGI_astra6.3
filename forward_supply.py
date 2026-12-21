"""As-known arrival dates for conditional planning. No synthetic arrival events.

An ETRAC is scoped to the exact part, line and SOI. An open impact can have
an estimated completion date (ECD) without an actual arrival. Planning dates
are not evidence of physical availability. All instants use epoch minutes.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from etrac import materialize, minute, stamp

WEEKS = 3


@dataclass(frozen=True)
class ArrivalPolicy:
    # The site can specify a conservative receiving time for date-only inputs.
    # These defaults are synthetic. The three-week cap is a planning rule.
    date_minute: int = 0
    overdue_minutes: int | None = 0

    def __post_init__(self):
        if type(self.date_minute) is not int or not 0 <= self.date_minute < 1440:
            raise ValueError("Invalid site time for a date-only ECD")
        if self.overdue_minutes is not None and (
            type(self.overdue_minutes) is not int or self.overdue_minutes < 0
        ):
            raise ValueError("Invalid policy for overdue estimates")


@dataclass(frozen=True)
class Arrival:
    impact: str
    part: str
    line: str
    soi: str
    ecd: str | None
    actual_arrival: str | None
    source_state: str
    recorded_at: str
    effective_at: str
    used: int | None
    capped: bool
    overdue: bool

    @property
    def restricted(self):
        return not self.actual_arrival and self.source_state != "removed"


@dataclass(frozen=True)
class Release:
    """Explicit, as-known projection for one named aircraft hold."""

    aircraft: str
    hold: str
    recorded: int
    estimated: int | None


def local(t, zone):
    return datetime.fromtimestamp(t * 60, ZoneInfo(zone))


def wall_time(value, zone):
    """Reject nonexistent or ambiguous site times rather than shifting a date."""
    z = ZoneInfo(zone)
    first = value.replace(tzinfo=z)
    if first.utcoffset() != first.replace(fold=1).utcoffset():
        raise ValueError("Ambiguous site time. Supply a timezone-aware minute")
    return int(first.timestamp() // 60)


def cap(cutoff, zone):
    # Same local time three calendar weeks later, including a DST change.
    return wall_time(
        local(cutoff, zone).replace(tzinfo=None) + timedelta(weeks=WEEKS), zone
    )


def on_date(value, zone, clock):
    day = date.fromisoformat(value)
    if value != day.isoformat():
        raise ValueError("Expected YYYY-MM-DD")
    return wall_time(datetime.combine(day, time()) + timedelta(minutes=clock), zone)


def estimate(ecd, cutoff, zone, policy):
    """Return the actual lower limit used by the solver, cap flag and late flag."""
    if not ecd:
        return None, False, False
    date_only = len(ecd) == 10
    due = on_date(ecd, zone, policy.date_minute) if date_only else minute(ecd)
    past = (
        date.fromisoformat(ecd) < local(cutoff, zone).date()
        if date_only
        else due < cutoff
    )
    if past:
        if policy.overdue_minutes is None:
            return None, False, True
        due = cutoff + policy.overdue_minutes
    limit = cap(cutoff, zone)
    return max(cutoff, min(due, limit)), due > limit, past


def arrivals(records, index, cutoff, zone, policy=ArrivalPolicy()):
    """Read only effective revisions available by the physical planning cutoff.

    The source may omit status entirely and supply just ecd, actual_arrival
    and normal identity, need and audit fields. An actual can only be entered
    for a part already in hand. A removal withdraws the impact. Reopening it
    requires a fresh arrival. No receipt feed or transaction is required.
    """
    seen = {}
    events = []
    for raw in records:
        recorded = minute(raw["recorded_at"])
        if recorded > cutoff:
            continue
        at = minute(raw["effective_at"])
        if at > cutoff:
            continue
        actual = raw.get("actual_arrival") or None
        state = raw.get("status") or ("received" if actual else "open")
        if actual:
            if state in ("removed", "reopened"):
                raise ValueError("Contradictory arrival and withdrawal")
            entered = on_date(actual, zone, 0) if len(actual) == 10 else minute(actual)
            if entered > cutoff or entered > recorded:
                raise ValueError("An actual arrival cannot be in the future")
            state = "received"
        elif state == "received":
            raise ValueError("Missing actual arrival date")
        if state not in ("open", "received", "removed", "reopened"):
            raise ValueError("Unsupported ETRAC state")
        event = dict(
            raw,
            status=state,
            ecd=raw.get("ecd") or "",
            need_at=raw.get("need_at") or "",
            part_name=raw.get("part_name") or raw["part_number"],
        )
        events.append(event)
        seen[(raw["etrac_id"], stamp(at), stamp(recorded))] = raw
    result = []
    for row in materialize(events, index, cutoff, zone=zone):
        source = seen[(row["id"], row["effective_at"], row["recorded_at"])]
        ecd = source.get("ecd") or None
        used, capped, overdue = (
            estimate(ecd, cutoff, zone, policy)
            if row["active"]
            else (None, False, False)
        )
        result.append(
            Arrival(
                row["id"],
                row["part_number"],
                row["line_number"],
                row["soi"],
                ecd,
                source.get("actual_arrival") or None,
                row["status"],
                row["recorded_at"],
                row["effective_at"],
                used,
                capped,
                overdue,
            )
        )
    return tuple(result)


def releases(records, cutoff):
    """Keep the last estimate known by cutoff. An undated hold stays a hard stop."""
    latest, seen = {}, set()
    for r in records:
        if type(r.recorded) is not int:
            raise ValueError("Missing release observation")
        if r.recorded > cutoff:
            continue
        key = (r.aircraft, r.hold)
        if (
            not all(key)
            or (key, r.recorded) in seen
            or r.estimated is not None
            and type(r.estimated) is not int
        ):
            raise ValueError("Invalid hold estimate")
        seen.add((key, r.recorded))
        if key not in latest or latest[key].recorded < r.recorded:
            latest[key] = r
    return tuple(latest[k] for k in sorted(latest))
