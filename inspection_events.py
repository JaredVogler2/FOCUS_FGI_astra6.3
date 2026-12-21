"""Customer inspection source events, replayed independently of any proposed schedule."""

from collections import defaultdict
from dataclasses import dataclass, replace

from model import Job


@dataclass(frozen=True, order=True)
class Link:
    """Exact source identity. The same baseline SOI may occur on more than one line."""

    aircraft: str
    line_number: str
    soi: str

    def __post_init__(self):
        if not all(
            isinstance(s, str) and s.strip()
            for s in (self.aircraft, self.line_number, self.soi)
        ):
            raise ValueError("Incomplete inspection identity")


@dataclass(frozen=True)
class Inspection:
    link: Link
    key: str  # Unique normalized baseline operation in the planning case.
    expected: int
    opening: Job
    estimate: Job
    validation: Job

    def __post_init__(self):
        if (
            not isinstance(self.key, str)
            or not self.key.strip()
            or type(self.expected) is not int
            or self.expected < 0
        ):
            raise ValueError("Missing baseline key or invalid expected tag count")
        for job in (self.opening, self.estimate, self.validation):
            if not isinstance(job, Job) or job.aircraft != self.link.aircraft:
                raise ValueError("Inspection template aircraft")
            if type(job.minutes) is not int or job.minutes <= 0 or not job.roles:
                raise ValueError("Missing inspection demand")
        if self.opening.rework or self.validation.rework or not self.estimate.rework:
            raise ValueError("Inspection phase types")


@dataclass(frozen=True)
class Fact:
    event_id: str
    link: Link
    kind: str
    at: int  # physical effective minute
    recorded: int  # first available minute of this revision
    sequence: int = 0
    tag: str | None = None  # unique normalized CI work order
    work: Job | None = None  # full job facts on issue or revision


@dataclass(frozen=True)
class Tag:
    key: str
    work: Job
    issued: int
    state: str = "open"
    ended: int | None = None
    recorded: int | None = None


@dataclass(frozen=True)
class Balance:
    spec: Inspection
    started: int | None = None
    writeup: int | None = None
    validated: int | None = None
    closed: int | None = None
    closed_recorded: int | None = None
    failed: int = 0
    tags: tuple[Tag, ...] = ()

    @property
    def outstanding(self):
        return tuple(t for t in self.tags if t.state == "open")

    @property
    def remaining(self):
        # A completed or cancelled finding is still a finding that was written.
        # A failed recheck does not initiate another full allowance.
        if self.writeup is not None or self.failed:
            return 0
        return max(0, self.spec.expected - len(self.tags))

    @property
    def can_validate(self):
        return (
            self.writeup is not None and not self.outstanding and self.validated is None
        )

    @property
    def phase(self):
        if self.closed is not None:
            return "Closed"
        if self.validated is not None:
            return "Ready to close"
        if self.can_validate:
            return "Ready to revalidate"
        if self.started is None:
            return "Awaiting start"
        if self.writeup is None:
            return "Write-up open"
        return "Address findings"

    @property
    def estimated_minutes(self):
        j = self.spec.estimate
        return self.remaining * j.minutes * len(j.roles)

    @property
    def actual_minutes(self):
        return sum(t.work.minutes * len(t.work.roles) for t in self.outstanding)


def visible(specs, facts, cutoff):
    """A revision replaces the same source event, never the original frozen plan."""
    if type(cutoff) is not int:
        raise ValueError("Inspection cutoff")
    if len({s.link for s in specs}) != len(specs) or len({s.key for s in specs}) != len(
        specs
    ):
        raise ValueError("Duplicate inspection mapping")
    links = {s.link for s in specs}
    keys = {s.key for s in specs}
    versions, latest, ids = {}, {}, {}
    for row in facts:
        if type(row.recorded) is not int:
            raise ValueError("Missing inspection recording time")
        if row.recorded > cutoff:
            continue
        if type(row.at) is not int or type(row.sequence) is not int:
            raise ValueError("Invalid inspection event time or sequence")
        if (
            not isinstance(row.event_id, str)
            or not row.event_id.strip()
            or row.link not in links
        ):
            raise ValueError("Unresolved inspection event or aircraft / line / SOI")
        if versions.setdefault((row.event_id, row.recorded), row) != row:
            raise ValueError("Ambiguous inspection revision")
        if ids.setdefault(row.event_id, (row.link, row.tag)) != (row.link, row.tag):
            raise ValueError("Inspection event identity changed")
        prior = latest.get(row.event_id)
        if prior is None or prior.recorded < row.recorded:
            latest[row.event_id] = row
    seen, owners = set(), {}
    selected = []
    for row in sorted(latest.values(), key=lambda e: (e.at, e.sequence, e.event_id)):
        # A correction known at this cutoff supersedes the old version, even
        # when its corrected effective date moves into the future.
        if row.at > cutoff:
            continue
        if row.kind == "retracted":
            if row.work is not None:
                raise ValueError("Retraction cannot issue work")
            continue
        order = row.link, row.at, row.sequence
        if order in seen:
            raise ValueError("Ambiguous inspection sequence")
        seen.add(order)
        if row.tag is not None and (
            not isinstance(row.tag, str)
            or not row.tag.strip()
            or row.tag in keys
            or owners.setdefault(row.tag, row.link) != row.link
        ):
            raise ValueError("Ambiguous inspection tag owner")
        selected.append(row)
    return tuple(selected)


def fold(spec, facts):
    state = Balance(spec)
    tags = {}
    for e in facts:
        k, kind = e.tag, e.kind
        if state.closed is not None:
            raise ValueError("Inspection event after baseline close")
        if (kind in ("issued", "revised", "resolved", "cancelled", "reopened")) != (
            k is not None
        ):
            raise ValueError("Inspection event requires correct tag identity")
        if kind in ("issued", "revised"):
            if (
                not isinstance(e.work, Job)
                or e.work.aircraft != spec.link.aircraft
                or not e.work.rework
            ):
                raise ValueError("Invalid actual CI demand or owner")
            if (
                type(e.work.minutes) is not int
                or e.work.minutes <= 0
                or not e.work.roles
            ):
                raise ValueError("Missing actual CI effort")
        elif e.work is not None:
            raise ValueError("Unexpected inspection work")
        if kind == "started":
            if state.started is not None:
                raise ValueError("Duplicate inspection start")
            state = replace(state, started=e.at)
            continue
        if state.started is None:
            raise ValueError("Inspection has not started")
        if kind == "issued":
            if k in tags:
                raise ValueError("Duplicate CI issue")
            tags[k] = Tag(k, e.work, e.at)
            state = replace(state, validated=None)
        elif kind in ("resolved", "cancelled", "revised", "reopened"):
            tag = tags.get(k)
            if not tag or (kind == "reopened") == (tag.state == "open"):
                raise ValueError("Invalid CI tag transition")
            if kind == "reopened":
                tags[k] = replace(tag, state="open", ended=None, recorded=None)
                state = replace(state, validated=None)
            elif kind == "revised":
                tags[k] = replace(tag, work=e.work)
            else:
                tags[k] = replace(tag, state=kind, ended=e.at, recorded=e.recorded)
        elif kind in ("inspection_complete", "writeup_complete"):
            if state.writeup is not None:
                raise ValueError("Duplicate write-up completion")
            state = replace(state, writeup=e.at)
        elif kind == "writeup_reopened":
            if state.writeup is None:
                raise ValueError("Write-up already open")
            state = replace(state, writeup=None, validated=None)
        elif kind in ("validation_passed", "validation_failed"):
            if (
                state.writeup is None
                or state.validated is not None
                or any(t.state == "open" for t in tags.values())
            ):
                raise ValueError(
                    "Revalidation requires completed write-up and all CI tags addressed"
                )
            if kind == "validation_passed":
                state = replace(state, validated=e.at)
            else:
                state = replace(state, writeup=None, failed=state.failed + 1)
        elif kind == "baseline_completed":
            if state.validated is None:
                raise ValueError("Baseline close requires successful revalidation")
            state = replace(state, closed=e.at, closed_recorded=e.recorded)
        else:
            raise ValueError("Unsupported inspection event")
    return replace(state, tags=tuple(sorted(tags.values(), key=lambda t: t.key)))


def replay(specs, facts, cutoff):
    specs = tuple(specs)
    rows = defaultdict(list)
    for row in visible(specs, facts, cutoff):
        rows[row.link].append(row)
    return {s.key: fold(s, rows[s.link]) for s in sorted(specs, key=lambda s: s.key)}
