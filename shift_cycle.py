"""Immutable dispatch baselines, source observations and adjacent-cut reconciliation."""

import json
from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Decimal
from functools import cached_property
from hashlib import sha256

from etrac import stamp
from verify import verify


def fingerprint(obj):
    return sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Assignment:
    job: str
    aircraft: str
    team: str
    crew: tuple[str, ...]
    start: int
    end: int
    protected: bool
    line_number: str | None = None
    bemsids: tuple[str, ...] = ()
    superintendent: str | None = None
    mbu: str | None = None
    source_soi: str | None = None

    @property
    def effort(self):
        return (self.end - self.start) * len(self.crew)

    def public(self):
        fields = asdict(self)
        return {
            "soi": fields.pop("source_soi") or self.job,
            **fields,
            "start": stamp(self.start),
            "end": stamp(self.end),
            "minutes": self.effort,
        }


@dataclass(frozen=True)
class Appointment:
    """A real, unscored inspection duty on a baseline SOI."""

    phase: str
    soi: str
    assignment: Assignment

    def public(self):
        return self.assignment.public() | {"phase": self.phase, "soi": self.soi}


@dataclass(frozen=True)
class Completion:
    job: str
    # A prerequisite can be a time anchor without an aircraft mapping.
    # Retain that fact, but never award performance credit for it.
    aircraft: str | None
    finished: int
    observed: int


@dataclass(frozen=True)
class Cut:
    at: int
    open_work: tuple[tuple[str, str], ...]
    done: tuple[Completion, ...] = ()

    def __post_init__(self):
        keys = [k for k, _ in self.open_work] + [c.job for c in self.done]
        if len(set(keys)) != len(keys):
            raise ValueError("ambiguous open or completion evidence")
        if any(not c.finished <= c.observed <= self.at for c in self.done):
            raise ValueError("completion unavailable at cutoff")

    @cached_property
    def id(self):
        return fingerprint(asdict(self))


@dataclass(frozen=True)
class Frozen:
    source: Cut
    until: int
    assignments: tuple[Assignment, ...]
    materials: str
    labor: str | None = None
    inspection_revision: str | None = None
    appointments: tuple[Appointment, ...] = ()

    def __post_init__(self):
        known = dict(self.source.open_work)
        if self.until <= self.source.at or len(
            set(a.job for a in self.assignments)
        ) != len(self.assignments):
            raise ValueError("invalid frozen interval or duplicate")
        if self.appointments and (
            not self.inspection_revision
            or any(
                a.phase not in ("opening", "revalidation") for a in self.appointments
            )
        ):
            raise ValueError("unverified inspection duty")
        all_work = self.assignments + tuple(d.assignment for d in self.appointments)
        if len(all_work) != len({a.job for a in all_work}):
            raise ValueError("duplicate inspection duty")
        for a in all_work:
            if (
                known.get(a.job) != a.aircraft
                or not a.crew
                or len(set(a.crew)) != len(a.crew)
                or (
                    a.bemsids
                    and (
                        len(a.bemsids) != len(a.crew)
                        or len(set(a.bemsids)) != len(a.crew)
                    )
                )
                or not self.source.at <= a.start < a.end <= self.until
            ):
                raise ValueError("invalid assignment")

    def payload(self):
        result = asdict(self)
        # Only store a distinct public SOI when the case key includes a namespace.
        for a in result["assignments"] + tuple(
            d["assignment"] for d in result["appointments"]
        ):
            if a["source_soi"] is None:
                a.pop("source_soi")
        if self.labor is None:
            # Keep the canonical representation of archival plans without a labor feed.
            result.pop("labor")
        if self.inspection_revision is None:
            result.pop("inspection_revision")
            result.pop("appointments")
        return result

    @cached_property
    def id(self):
        return fingerprint(self.payload())

    def public(self):
        return dict(
            id=self.id,
            labor_revision=self.labor,
            source=self.source.id,
            start=stamp(self.source.at),
            end=stamp(self.until),
            material_revision=self.materials,
            assignments=[a.public() for a in self.assignments],
            **(
                dict(
                    inspection_revision=self.inspection_revision,
                    appointments=[a.public() for a in self.appointments],
                )
                if self.inspection_revision is not None
                else {}
            ),
        )


def freeze(
    case,
    plan,
    until,
    observations=(),
    materials=(),
    *,
    lines=None,
    organization=None,
    labor=None,
):
    """Freeze only after independent verification. Future placements never become obligations."""
    verify(case, plan)
    opened = tuple(
        sorted(
            (k, r.aircraft)
            for r in case.rows
            for k in r.open_jobs
            if case.is_operation(k)
        )
    )
    source = Cut(case.cutoff, opened, tuple(sorted(observations, key=lambda x: x.job)))
    for d in source.done:
        if d.job not in case.completed or case.completed[d.job][1] != d.finished:
            raise ValueError("observation does not match cutoff anchor")
    assignments, appointments = [], []
    index = lines or {}
    tag_lines = {
        tag.key: state.spec.link.line_number
        for state in (case.inspections.balances.values() if case.inspections else ())
        for tag in state.tags
    }
    shift = {s.start for s in case.slots if s.shift == case.slots[0].shift}
    if any((s.start < until) != (s.start in shift) for s in case.slots):
        raise ValueError("cut must separate shifts")
    for b in plan.work:
        if b.start in shift:
            j = case.jobs[b.key]
            team = j.team or j.roles[0]
            position, unit = (
                organization[team] if organization is not None else (None, None)
            )
            ids = tuple(case.slots[0].roster[name].bemsid for name in b.crew)
            extra = case.inspections.activities.get(b.key) if case.inspections else None
            key = extra.baseline if extra else b.key
            line = index[key].line_number if key in index else None
            source_soi = None
            if key in tag_lines:
                if line is not None and line != tag_lines[key]:
                    raise ValueError("CI tag line mismatch")
                line = tag_lines[key]
            if case.inspections and key in case.inspections.balances:
                owner = case.inspections.balances[key].spec.link
                if line is not None and line != owner.line_number:
                    raise ValueError("inspection line mismatch")
                line = owner.line_number
                source_soi = owner.soi if key != owner.soi else None
            if (
                case.inspections
                and key in index
                and index[key].soi != (source_soi or key)
            ):
                raise ValueError("inspection SOI mismatch")
            entry = Assignment(
                key,
                j.aircraft,
                team,
                b.crew,
                b.start,
                b.start + j.minutes,
                b in case.locks,
                line,
                ids if all(ids) else (),
                position,
                unit,
                source_soi,
            )
            if extra:
                appointments.append(Appointment(extra.phase, owner.soi, entry))
            else:
                assignments.append(entry)
    return Frozen(
        source,
        until,
        tuple(sorted(assignments, key=lambda a: (a.start, a.job))),
        fingerprint(materials),
        labor,
        case.inspections.revision if case.inspections else None,
        tuple(
            sorted(appointments, key=lambda d: (d.assignment.start, d.assignment.job))
        ),
    )


def grade(rows):
    """Pool standard minutes before rounding. Incomplete evidence withholds score."""
    if not rows or any(r.get(k) is None for r in rows for k in "BEPXS"):
        return None
    for row in rows:
        b, e, p, x, s = (row[k] for k in "BEPXS")
        if (
            any(type(v) is not int or v < 0 for v in (b, e, p, x, s))
            or p + e > b
            or s > b
        ):
            raise ValueError("inconsistent minute ledger")
    b, e, p, x, s = (sum(row[k] for row in rows) for k in "BEPXS")
    if b == e:
        return None
    net = Decimal(b - e)
    v = 60 * min(1, Decimal(p + x) / net) + 40 * Decimal(p) / net - 10 * Decimal(s) / b
    return float(
        max(Decimal(0), min(Decimal(100), v)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
    )


def compare(frozen, closing):
    """Evaluate (opening, closing]. Never award for absence or for a replacement assignment."""
    if closing.at != frozen.until:
        raise ValueError("require adjacent cutoff")
    opening = frozen.source
    pool = dict(closing.open_work)
    done = {c.job: c for c in closing.done}
    outcomes = []
    totals = {}
    for a in frozen.assignments:
        t = totals.setdefault(
            a.team,
            dict(
                team=a.team,
                superintendent=a.superintendent,
                mbu=a.mbu,
                at=stamp(opening.at),
                B=0,
                P=0,
                E=0,
                X=0,
                S=0,
                planned=0,
                earned=0,
                unresolved=0,
            ),
        )
        if (a.superintendent, a.mbu) != (t["superintendent"], t["mbu"]):
            raise ValueError("inconsistent organization for team at cutoff")
        t["B"] += a.effort
        t["planned"] += 1
        c = done.get(a.job)
        if c and c.aircraft == a.aircraft and opening.at < c.finished <= closing.at:
            state = "Completed"
            t["earned"] += 1
            t["P"] += a.effort
        elif pool.get(a.job) == a.aircraft:
            state = "Still open"
        else:
            state = "Unresolved"
            t["unresolved"] += 1
        outcomes.append(
            {
                **a.public(),
                "state": state,
                "finished": stamp(c.finished) if c else None,
                "observed": stamp(c.observed) if c else None,
            }
        )
    for t in totals.values():
        if t["unresolved"]:
            t["P"] = None
        t["score"] = grade([t])
    rows = list(totals.values())
    assigned = {a.job for a in frozen.assignments}
    planned = sum(a.effort for a in frozen.assignments)
    return dict(
        plan_id=frozen.id,
        opening=opening.id,
        closing=closing.id,
        start=stamp(opening.at),
        end=stamp(closing.at),
        outcomes=outcomes,
        teams=rows,
        score=grade(rows),
        planned=len(outcomes),
        earned=sum(r["earned"] for r in rows),
        still_open=sum(o["state"] == "Still open" for o in outcomes),
        unresolved=sum(r["unresolved"] for r in rows),
        planned_minutes=planned,
        earned_minutes=sum(o["minutes"] for o in outcomes if o["state"] == "Completed"),
        new_open=sorted(pool.keys() - dict(opening.open_work).keys()),
        unplanned=sorted(
            c.job
            for c in closing.done
            if c.aircraft is not None
            and c.job not in assigned
            and opening.at < c.finished <= closing.at
        ),
    )


def progress_summary(items):
    due = [x for x in items if x["due"]]
    confirmed = [x for x in items if x["state"] == "Confirmed"]
    return dict(
        planned=len(items),
        due=len(due),
        confirmed=len(confirmed),
        confirmed_due=sum(x["state"] == "Confirmed" for x in due),
        late=sum(x["state"] != "Confirmed" for x in due),
        blocked=sum(x["state"] == "Blocked" for x in items),
        due_minutes=sum(x["minutes"] for x in due),
        earned_minutes=sum(x["minutes"] for x in confirmed),
        gap_minutes=sum(x["minutes"] for x in due if x["state"] != "Confirmed"),
        on_time=sum(
            x["state"] == "Confirmed" and x["finished"] <= x["end"] for x in due
        ),
    )


def track(frozen, asof, observations, reports, shortages, parents):
    """Read-only as-of projection. Local reports cannot supply source confirmation."""
    if not frozen.source.at <= asof < frozen.until:
        raise ValueError("tracker outside frozen shift")
    active = {}
    for p in shortages:
        if p["active"]:
            active.setdefault(p["job"], []).append(p)
    signals = {r["job"]: r["state"] for r in reports}
    visible = [c for c in observations if c.observed <= asof]
    # Fail closed on impossible observations or duplicates even in provisional tracking.
    verified = Cut(asof, (), tuple(visible))
    done = {c.job: c for c in verified.done}
    keys = {a.job for a in frozen.assignments}
    rows = []
    for a in frozen.assignments:
        c = done.get(a.job)
        if c and (c.aircraft != a.aircraft or c.finished <= frozen.source.at):
            raise ValueError("wrong shift or aircraft")
        pending = [k for k in parents.get(a.job, ()) if k in keys and k not in done]
        reason = None
        if c:
            state = "Confirmed"
        elif a.job in active:
            state = "Blocked"
            reason = ", ".join(p["id"] + " · " + p["name"] for p in active[a.job])
        elif a.start <= asof and pending:
            state = "Blocked"
            reason = "Waiting for " + ", ".join(pending)
        elif a.end <= asof:
            state = "Overdue"
        elif a.start <= asof:
            state = "In window"
        else:
            state = "Upcoming"
        rows.append(
            {
                **a.public(),
                "state": state,
                "due": a.end <= asof,
                "reason": reason,
                "etracs": [p["id"] for p in active.get(a.job, ())],
                "waiting_for": pending,
                "reported": signals.get(a.job),
                "finished": stamp(c.finished) if c else None,
                "observed": stamp(c.observed) if c else None,
                "late_minutes": max(0, asof - a.end) if not c else 0,
            }
        )

    return dict(
        plan_id=frozen.id,
        asof=stamp(asof),
        provisional=True,
        rows=rows,
        summary=progress_summary(rows),
        teams=[
            {"team": team, **progress_summary([x for x in rows if x["team"] == team])}
            for team in sorted(set(x["team"] for x in rows))
        ],
    )


def restore(raw):
    data = json.loads(raw)
    s = data["source"]
    source = Cut(
        s["at"],
        tuple(tuple(row) for row in s["open_work"]),
        tuple(Completion(**row) for row in s["done"]),
    )
    assignments = tuple(
        Assignment(
            **{**a, "crew": tuple(a["crew"]), "bemsids": tuple(a.get("bemsids", ()))}
        )
        for a in data["assignments"]
    )
    appointments = []
    for d in data.get("appointments", ()):
        a = d["assignment"]
        booked = Assignment(
            **{**a, "crew": tuple(a["crew"]), "bemsids": tuple(a["bemsids"])}
        )
        appointments.append(Appointment(d["phase"], d["soi"], booked))
    return Frozen(
        source,
        data["until"],
        assignments,
        data["materials"],
        data.get("labor"),
        data.get("inspection_revision"),
        tuple(appointments),
    )


class Archive:
    """Append once per synthetic cutoff. Reuse the captured baseline on replay."""

    def __init__(self, path):
        self.path = path

    def record(self, sequence):
        import sqlite3
        from contextlib import closing

        captured = []
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS frozen_shifts (cutoff INTEGER PRIMARY KEY, plan_id TEXT UNIQUE, payload TEXT)"
            )
            for candidate in sequence:
                raw = json.dumps(candidate.payload(), sort_keys=True)
                db.execute(
                    "INSERT OR IGNORE INTO frozen_shifts VALUES(?,?,?)",
                    (candidate.source.at, candidate.id, raw),
                )
                stored = db.execute(
                    "SELECT plan_id,payload FROM frozen_shifts WHERE cutoff=?",
                    (candidate.source.at,),
                ).fetchone()
                if not stored or (candidate.id, raw) != stored:
                    raise ValueError("frozen plan conflict or corruption")
                actual = restore(stored[1])
                if actual.id != stored[0]:
                    raise ValueError("frozen readback failed")
                if captured and actual.source.at != captured[-1].until:
                    raise ValueError("nonadjacent shifts")
                captured.append(actual)
        self.baselines = tuple(captured)
        return self.baselines

    def closure(self, plan_id):
        for i, baseline in enumerate(self.baselines[:-1]):
            if baseline.id == plan_id:
                return compare(baseline, self.baselines[i + 1].source)
        raise ValueError("No closed shift for this plan in this view")
