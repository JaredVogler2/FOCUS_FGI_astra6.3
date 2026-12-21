"""Synthetic four-shift exercise using the real FGI planner and frozen assignment ledger."""

from dataclasses import replace
from functools import lru_cache

from demo_shifts import ROSTERS, SPAN, START, fixture, utc
from etrac import Operation, materialize, stamp
from fgi_scope import Event, evaluate
from inspection_catalog import bind_baselines
from inspection_events import Fact, Link
from inspections import prepare
from model import Booking, Case, Edge, Job, Rule
from planner import solve
from shift_cycle import Completion, compare, freeze
from verify import verify
import workforce

AIRCRAFT = "SIM-901"
OTHER = "SIM-902"
LINE = "0901"
PART = "SIM-RECEIPT"
IMPACT = "CI-01-012"


def demand(team, minutes, *, count=1, aircraft=AIRCRAFT, **kwargs):
    return Job(
        aircraft,
        minutes,
        (team,) * count,
        team=team,
        requirements=((workforce.CERTS[team],),),
        **kwargs,
    )


def families():
    # Synthetic normalized operation index and explicit per-SOI estimates.
    index = [
        (f"CHECK-{n:02}", Link(AIRCRAFT, LINE, f"CHECK-{n:02}")) for n in range(1, 10)
    ]
    index.append(("FINAL-RELEASE", Link(AIRCRAFT, LINE, "FINAL-RELEASE")))
    allowances = {f"CHECK-{n:02}": 30 for n in range(1, 10)}

    def requirements(link):
        return (
            demand("Quality", 45, aircraft=link.aircraft),
            demand("Interiors", 60, rework=True, aircraft=link.aircraft),
            demand("Quality", 45, aircraft=link.aircraft),
        )

    return bind_baselines(index, allowances, requirements)


def history():
    specs = families()
    records = []

    def add(n, at, kind, i=None, *, recorded=None):
        tag = f"CI-{n:02}-{i:03}" if i is not None else None
        work = None
        if kind == "issued":
            work = demand(
                "Interiors",
                90 if i % 6 == 0 else 60,
                count=2 if i % 6 == 0 else 1,
                parts=(PART,) if tag == IMPACT else (),
                rework=True,
            )
        records.append(
            Fact(
                f"Event-{len(records) + 1:03}",
                specs[n - 1].link,
                kind,
                START + at,
                START + (at if recorded is None else recorded),
                len(records),
                tag,
                work,
            )
        )

    add(1, 15, "started")
    for i in range(1, 13):
        add(1, 60 + i * 5, "issued", i)
    for i in range(1, 6):
        add(1, 225 if i < 5 else 335, "resolved", i, recorded=230 if i < 5 else 340)
    add(2, SPAN + 15, "started")
    for i in range(1, 35):
        add(2, SPAN + 60 + 3 * i, "issued", i)
    add(1, SPAN + 90, "writeup_complete")
    add(2, SPAN + 180, "writeup_complete")
    for i in range(6, 13):
        add(1, SPAN + (105 if i <= 8 else 255 if i <= 11 else 420), "resolved", i)
    add(1, 2 * SPAN + 60, "validation_passed")
    for i in range(1, 11):
        add(2, 2 * SPAN + (105 if i <= 4 else 255 if i <= 8 else 420), "resolved", i)
    add(1, 3 * SPAN + 45, "baseline_completed")
    return tuple(records)


def materials(at):
    base = dict(
        etrac_id=PART,
        soi=IMPACT,
        line_number=LINE,
        part_number="SIM-P12",
        part_name="Inspection trim insert",
        need_at=stamp(START + SPAN + 15),
        ecd=stamp(START + SPAN + 60),
    )
    records = [
        dict(base, status=status, recorded_at=stamp(when), effective_at=stamp(when))
        for status, when in (("open", START + 120), ("received", START + SPAN + 110))
    ]
    return materialize(records, {IMPACT: Operation(LINE, IMPACT)}, at)


def raw_case(index):
    """Two synthetic aircraft share the illustrative shift rosters and one protected duty."""
    at = START + index * SPAN
    jobs, events, known, done = {}, [], [], {}

    def event(a, kind, key):
        events.append(Event(utc(START - 1440), len(events), a, kind, key))

    for a in [AIRCRAFT, OTHER]:
        event(a, "scheduled_date", "2031-03-17")
    for i, s in enumerate(families()):
        # The final 30 min close is distinct from opening and the customer recheck.
        jobs[s.key] = demand(
            "Quality", 30, earliest=START + (i if i < 2 else i + 2) * SPAN
        )
        event(AIRCRAFT, "open_job", s.key)
    jobs["FINAL-RELEASE"] = demand(
        "Quality", 45, parents=tuple(Edge(s.key) for s in families())
    )
    event(AIRCRAFT, "open_job", "FINAL-RELEASE")
    for i in range(6):
        key = f"OTHER-{i + 1:02}"
        start = START + SPAN * i + 15
        jobs[key] = demand("Interiors", 60, aircraft=OTHER, earliest=start)
        if i < index:
            done[key] = (start, start + 60)
            known.append(Completion(key, OTHER, start + 60, start + 60))
        else:
            event(OTHER, "open_job", key)
    template = fixture()[0].slots[:9]
    slots = tuple(
        replace(
            s,
            start=s.start + (i - i % 3) * SPAN,
            end=s.end + (i - i % 3) * SPAN,
            shift=i,
            allowed=frozenset((AIRCRAFT, OTHER)),
        )
        for i in range(index, index + 40)
        for s in template
        if s.shift == i % 3
    )
    locks = (Booking(f"OTHER-{index + 1:02}", at + 15, (ROSTERS[index % 3][12],)),)
    case = Case(
        evaluate(events, utc(at), "UTC"),
        jobs,
        slots,
        at,
        "UTC",
        {AIRCRAFT: Rule(((0, 4),), "release"), OTHER: Rule(((0, 2),), "release")},
        frozenset(p["id"] for p in materials(at) if p["status"] == "received"),
        done,
        locks,
    )
    return case, known


def confirmed(states):
    records = []
    for k, b in states.items():
        a = b.spec.link.aircraft
        if b.closed is not None:
            records.append(Completion(k, a, b.closed, b.closed_recorded))
        records.extend(
            Completion(t.key, a, t.ended, t.recorded)
            for t in b.tags
            if t.state == "resolved"
        )
    return records


@lru_cache(maxsize=5)
def snapshot(index):
    if type(index) is not int or index not in range(5):
        raise ValueError("Unknown inspection cutoff")
    source, previous = raw_case(index)
    specs = families()
    facts = history()
    case = prepare(source, specs, facts)
    evidence = case.inspections.balances
    previous.extend(confirmed(evidence))
    lines = {
        key: Operation(LINE if job.aircraft == AIRCRAFT else "0902", key)
        for key, job in case.jobs.items()
        if case.is_operation(key)
    }
    labor = workforce.history(case, records=())
    plan = solve(case, experience=labor)
    verify(case, plan)
    frozen = freeze(
        case,
        plan,
        case.cutoff + SPAN,
        previous,
        materials(case.cutoff),
        lines=lines,
        organization=workforce.ORG,
        labor=workforce.revision(labor),
    )
    return case, plan, frozen


if __name__ == "__main__":
    previous = None
    for index in range(5):
        case, plan, frozen = snapshot(index)
        states = case.inspections.balances
        first = states["CHECK-01"]
        print(
            stamp(case.cutoff),
            "CHECK-01",
            first.phase,
            "written",
            len(first.tags),
            "open",
            len(first.outstanding),
            "reserve",
            first.remaining,
            "all estimates",
            sum(s.remaining for s in states.values()),
            "appointments",
            len(frozen.appointments),
            "dispatch",
            len(frozen.assignments),
            "conditional fleet penalty",
            plan.total,
        )
        if previous is not None:
            close = compare(previous, frozen.source)
            print(
                "  Previous dispatch",
                close["earned"],
                "of",
                close["planned"],
                "confirmed",
            )
        previous = frozen
