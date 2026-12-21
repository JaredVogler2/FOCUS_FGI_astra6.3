"""Synthetic normalized facts. Integer minutes since epoch, half-open intervals."""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

if TYPE_CHECKING:
    from inspections import InspectionGraph

from fgi_scope import Result


@dataclass(frozen=True)
class Edge:
    parent: str
    kind: str = "FS"
    lag: int = 0


@dataclass(frozen=True)
class Job:
    aircraft: str
    minutes: int = 90
    roles: tuple[str, ...] = ("work",)
    parents: tuple[Edge, ...] = ()
    parts: tuple[str, ...] = ()
    tool: str = ""
    earliest: int = 0
    latest: int | None = None
    rework: bool = False
    hold: bool = False
    # Every member needs one intact holding from each group. None = missing census.
    requirements: tuple[tuple[str, ...], ...] | None = ()
    # Older single-team inputs use each position's role as its team.
    team: str | None = None


@dataclass(frozen=True)
class Holding:
    name: str
    start: int
    end: int
    active: bool = True


@dataclass(frozen=True)
class Person:
    pool: str
    valid_from: int = 0
    valid_until: int = 10**10
    budget: int = 430
    holdings: tuple[Holding, ...] = ()
    team: str | None = None
    bemsid: str | None = None


@dataclass(frozen=True)
class Slot:
    start: int
    end: int
    shift: int
    allowed: frozenset[str]
    roster: dict[str, Person]
    tools: dict[str, int] = field(default_factory=dict)
    external: tuple[tuple[str, str], ...] = ()  # person, aircraft
    last_start: int | None = None


@dataclass(frozen=True)
class PenaltyClock:
    """Synthetic contract. The first scheduled 744 stays separate from the admission gate."""

    basis: str = "original_744"
    day_offset: int = 1
    minute_of_day: int = 0
    anchor: date | None = None


@dataclass(frozen=True)
class Rule:
    # Marginal units per elapsed minute, changing at lateness offsets.
    curve: tuple[tuple[int, int], ...]
    milestone: str
    lag: int = 0
    clock: PenaltyClock = PenaltyClock()


@dataclass(frozen=True)
class Booking:
    key: str
    start: int
    crew: tuple[str, ...]


@dataclass(frozen=True)
class Case:
    rows: tuple[Result, ...]
    jobs: dict[str, Job]
    slots: tuple[Slot, ...]
    cutoff: int
    zone: str
    rules: dict[str, Rule]
    receipts: frozenset[str] = frozenset()
    completed: dict[str, tuple[int, int]] = field(default_factory=dict)
    locks: tuple[Booking, ...] = ()
    inspections: "InspectionGraph | None" = None
    # Additional all-or-none contract for open observation pairs. Timing stays
    # on the directed edge. Ordinary precedence does not imply this commitment.
    required_pairs: tuple[tuple[str, str], ...] = ()

    def is_operation(self, key):
        return self.inspections is None or key not in self.inspections.activities


@dataclass
class Plan:
    work: list[Booking]
    blocked: dict[str, str]
    finish: dict[str, int | None]
    penalties: dict[str, int | None]
    crew_choices: dict = field(default_factory=dict)
    inspection_revision: str | None = None

    @property
    def total(self):
        if None not in self.penalties.values():
            return sum(self.penalties.values())


def goal(row, zone, clock=PenaltyClock()):
    """Return an unambiguous physical minute or withhold a missing contract clock."""
    if clock.basis == "unconfirmed":
        return None
    if clock.basis == "fixed":
        base = clock.anchor
    elif clock.basis == "current_744":
        base = row.scheduled_date
    elif clock.basis == "original_744":
        base = row.first_scheduled_date or row.scheduled_date
    else:
        raise ValueError("Unknown penalty basis")
    if base is None:
        return None
    local = datetime.combine(base, time()) + timedelta(
        days=clock.day_offset, minutes=clock.minute_of_day
    )
    z = ZoneInfo(zone)
    first = local.replace(tzinfo=z)
    # A repeated or missing wall-clock minute is not an approved economic timestamp.
    if first.utcoffset() != first.replace(fold=1).utcoffset():
        return None
    return int(first.timestamp() // 60)


def eligible(case):
    return {
        k: case.jobs[k]
        for r in case.rows
        if r.status == "in_scope"
        for k in r.open_jobs
    }


def admit(c):
    def require(ok, why):
        if not ok:
            raise ValueError(why)

    day = datetime.fromtimestamp(c.cutoff * 60, ZoneInfo(c.zone)).date()
    seen = set()
    aircraft = set()
    for r in c.rows:
        require(r.aircraft not in aircraft, "duplicate aircraft")
        aircraft.add(r.aircraft)
        status = (
            "no_open_work"
            if not r.open_jobs
            else "unknown_date"
            if r.scheduled_date is None
            else "in_scope"
            if r.scheduled_date <= day
            else "pre_gate"
        )
        require(status == r.status, "scope mismatch")
        for k in r.open_jobs:
            require(
                k not in seen and k in c.jobs and c.jobs[k].aircraft == r.aircraft,
                "job identity",
            )
            seen.add(k)
    for k, (start, end) in c.completed.items():
        require(k not in seen and start <= end <= c.cutoff, "invalid completion")
    for j in c.jobs.values():
        require(
            type(j.minutes) is int and j.minutes > 0 and j.roles and all(j.roles),
            "demand",
        )
        require(
            j.team is None or isinstance(j.team, str) and j.team.strip(), "task team"
        )
        if j.requirements is not None:
            require(all(g and all(g) for g in j.requirements), "certification group")
        for e in j.parents:
            require(
                type(e.lag) is int
                and e.kind in {"FS", "SS", "FF", "SF", "SAME", "OVERLAP", "AFTER"}
                and (len(e.kind) == 2 or not e.lag),
                "edge",
            )
    require(
        len(set(c.required_pairs)) == len(c.required_pairs), "duplicate paired work"
    )
    for parent, observer in c.required_pairs:
        require(
            parent in seen
            and observer in seen
            and parent != observer
            and sum(
                e.parent == parent and e.kind in {"SAME", "OVERLAP"}
                for e in c.jobs[observer].parents
            )
            == 1,
            "invalid paired work",
        )
    for rule in c.rules.values():
        clock = rule.clock
        require(
            isinstance(clock, PenaltyClock)
            and clock.basis in ("original_744", "current_744", "fixed", "unconfirmed")
            and type(clock.minute_of_day) is int
            and 0 <= clock.minute_of_day < 1440
            and type(clock.day_offset) is int
            and (
                clock.anchor is None
                or clock.basis == "fixed"
                and type(clock.anchor) is date
            ),
            "penalty clock",
        )
        require(
            type(rule.lag) is int
            and rule.milestone in {"release", "handoff"}
            and rule.lag >= 0
            and (rule.milestone != "release" or rule.lag == 0),
            "milestone",
        )
        require(
            rule.curve
            and rule.curve[0][0] == 0
            and all(type(x) is int and x >= 0 for pair in rule.curve for x in pair)
            and all(a[0] < b[0] for a, b in zip(rule.curve, rule.curve[1:])),
            "curve",
        )
    end = c.cutoff
    shifts = {}
    last = -1
    identities, employees = {}, {}
    for s in c.slots:
        require(end <= s.start < s.end and last <= s.shift, "calendar")
        end, last = s.end, s.shift
        require(shifts.setdefault(last, s.roster) == s.roster, "mixed roster")
        for name, p in s.roster.items():
            require(
                p.team is None or isinstance(p.team, str) and p.team.strip(),
                "roster team",
            )
            if p.bemsid is not None:
                require(
                    isinstance(p.bemsid, str)
                    and p.bemsid.strip()
                    and identities.setdefault(name, p.bemsid) == p.bemsid
                    and employees.setdefault(p.bemsid, name) == name,
                    "ambiguous mechanic identifier",
                )
        require(
            all(
                p.pool and p.budget >= 0 and p.valid_from <= p.valid_until
                for p in s.roster.values()
            ),
            "person",
        )
        require(all(type(n) is int and n >= 0 for n in s.tools.values()), "tool")
    require(
        all(b.crew and len(set(b.crew)) == len(b.crew) for b in c.locks), "invalid lock"
    )
    require(len({b.key for b in c.locks}) == len(c.locks), "duplicate lock")
