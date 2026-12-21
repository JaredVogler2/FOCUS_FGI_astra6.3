"""Synthetic FGI eligibility reference. This module does not schedule jobs."""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Iterable
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Event:
    at: datetime
    sequence: int
    aircraft: str
    kind: str
    value: str


@dataclass(frozen=True)
class Result:
    aircraft: str
    scheduled_date: date | None
    open_jobs: tuple[str, ...]
    active_constraints: tuple[str, ...]
    status: str
    first_scheduled_date: date | None = None


def evaluate(
    events: Iterable[Event], cutoff: datetime, site_zone: str
) -> tuple[Result, ...]:
    """Replay known events through cutoff; never equate missing date with not due."""
    if cutoff.utcoffset() is None:
        raise ValueError("cutoff requires a timezone")
    site_day = cutoff.astimezone(ZoneInfo(site_zone)).date()
    visible = []
    for event in events:
        if event.at.utcoffset() is None:
            raise ValueError("event timestamps require a timezone")
        if event.at.astimezone(timezone.utc) <= cutoff.astimezone(timezone.utc):
            visible.append(event)
    states = {}
    original = {}
    seen = set()
    for e in sorted(visible, key=lambda x: (x.at.astimezone(timezone.utc), x.sequence)):
        key = (e.at.astimezone(timezone.utc), e.sequence)
        if key in seen:
            raise ValueError("ambiguous event ordering")
        seen.add(key)
        due, jobs, constraints = states.setdefault(e.aircraft, (None, set(), set()))
        if e.kind == "scheduled_date":
            due = date.fromisoformat(e.value) if e.value else None
            if due is not None:
                original.setdefault(e.aircraft, due)
        elif e.kind == "actual_unload":
            continue
        elif e.kind == "open_job":
            jobs.add(e.value)
        elif e.kind == "complete_job":
            jobs.discard(e.value)
        elif e.kind == "add_constraint":
            constraints.add(e.value)
        elif e.kind == "remove_constraint":
            constraints.discard(e.value)
        else:
            raise ValueError(f"unsupported event kind: {e.kind}")
        states[e.aircraft] = (due, jobs, constraints)
    return tuple(
        Result(
            a,
            due,
            tuple(sorted(jobs)),
            tuple(sorted(constraints)),
            "no_open_work"
            if not jobs
            else "unknown_date"
            if due is None
            else "in_scope"
            if due <= site_day
            else "pre_gate",
            original.get(a),
        )
        for a, (due, jobs, constraints) in sorted(states.items())
    )
