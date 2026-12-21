"""Disconnected Kiro rehearsal. Run from the full synthetic source tree.

The SQLite database is an already staged teaching model. Job definitions,
whole-SOI dependencies and approved rosters are stable across this example.
Event and part revisions use both knowledge clocks at each cutoff. Do not
point this script at a business database or infer real rules from its values.
"""

from contextlib import closing
from datetime import datetime, timezone
from itertools import count
import sqlite3

from etrac import Operation, minute, stamp
from fgi_scope import Event, evaluate
from forward_solver import schedule
from forward_supply import local
from migration.kit.prove_history import query
from model import Case, Edge, Holding, Job, Person, Rule, Slot
from shift_calendar import credit
from verify import check
from whole_soi import check_links, check_schedule

SITE = "America/New_York"
NIGHT = minute("2031-01-01T22:00-05:00")
MORNING = NIGHT + 480
AFTERNOON = MORNING + 480


def seed(db):
    """Use generic, deliberately repeated SOIs. Leading zeroes are significant."""
    db.executescript("""
        CREATE TABLE staged_jobs (job_key TEXT, line_number TEXT, soi TEXT,
                                  aircraft TEXT, minutes INTEGER);
        INSERT INTO staged_jobs VALUES
            ('A-01','0001','FIT',  'A',60),
            ('B-00','0002','PREP', 'B',60),
            ('B-01','0002','FIT',  'B',60),
            ('B-02','0002','CHECK','B',60),
            ('C-01','0003','PREP', 'C',60),
            ('C-02','0003','FIT',  'C',60),
            ('D-01','0004','CHECK','D',60);
        CREATE TABLE links (parent TEXT, child TEXT);
        INSERT INTO links VALUES ('C-01','A-01'),('B-00','B-01'),
                                 ('C-01','B-01'),('B-01','B-02');
        CREATE TABLE staged_events (
            source_id TEXT, event_id TEXT, version INTEGER, entity_key TEXT,
            kind TEXT, event_value TEXT, effective_at INTEGER, recorded_at INTEGER,
            observed_at INTEGER, revision_action TEXT, sequence_id INTEGER
        );
        CREATE TABLE part_payload (
            source_id TEXT, event_id TEXT, version INTEGER, line_number TEXT,
            soi TEXT, part_number TEXT, ecd TEXT, actual_arrival INTEGER,
            PRIMARY KEY (source_id, event_id, version)
        );
    """)

    def event(
        name, aircraft, kind, value, offset, *, version=1, recorded=None, observed=None
    ):
        at = NIGHT + offset
        known = recorded if recorded is not None else at
        received = observed if observed is not None else known
        db.execute(
            "INSERT INTO staged_events VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                "demo",
                name,
                version,
                aircraft,
                kind,
                value,
                at,
                known,
                received,
                "upsert" if version == 1 else "supersede",
                next(sequence),
            ),
        )

    sequence = count()
    for key, aircraft in db.execute(
        "SELECT job_key, aircraft FROM staged_jobs ORDER BY job_key"
    ):
        event("open-" + key, aircraft, "open_job", key, -1200)
    for aircraft, day in (("A", "01"), ("B", "01"), ("C", "09")):
        event("goal-" + aircraft, aircraft, "scheduled_date", "2031-01-" + day, -1400)
    # A revised goal is a new event. It does not correct the first goal away.
    event("new-goal", "B", "scheduled_date", "2031-01-02", -1100)
    event("unload", "B", "actual_unload", "2031-01-01", -50)
    event("hold", "B", "add_constraint", "review", -500)
    event("clear", "B", "remove_constraint", "review", -10, observed=NIGHT + 30)
    for key, offset in (("C-01", -420), ("B-00", -240), ("A-01", 90)):
        event("start-" + key, key[0], "start_job", key, offset)
        event("end-" + key, key[0], "complete_job", key, offset + 60)
    # The second revision exists in this database. It was not visible to the
    # 06:00 planner even though the part was already in hand then.
    for version, offset, visible, actual in (
        (1, -100, NIGHT - 100, None),
        (2, 420, MORNING + 10, MORNING - 60),
    ):
        event("material", "B", "part", "I1", offset, version=version, observed=visible)
        db.execute(
            "INSERT INTO part_payload VALUES (?,?,?,?,?,?,?,?)",
            (
                "demo",
                "material",
                version,
                "0002",
                "FIT",
                "SIM-PART",
                "2031-03-05",
                actual,
            ),
        )


def instant(t):
    return datetime.fromtimestamp(t * 60, timezone.utc)


def stage(db, cut):
    """Run all three kit queries on the same staged snapshot."""

    def clean(name):
        errors = [label for label, n in db.execute(query(name), {"cut": cut}) if n]
        check(not errors, "Rejected staging checks " + ", ".join(errors))

    clean("revision-checks")
    db.execute("DROP TABLE IF EXISTS temp.known")
    db.execute("CREATE TEMP TABLE known AS " + query("as-known"), {"cut": cut})
    db.execute("DROP TABLE IF EXISTS temp.staged_impacts")
    db.execute("""
        CREATE TEMP TABLE staged_impacts AS
        SELECT k.event_value AS impact_id, k.entity_key AS aircraft, p.line_number,
               p.soi, p.part_number, p.ecd, p.actual_arrival, k.recorded_at,
               k.effective_at
        FROM known k LEFT JOIN part_payload p USING (source_id, event_id, version)
        WHERE k.kind='part'
    """)
    clean("join-checks")


def anchored_history(db, cut, jobs):
    started, completed, events, opened = {}, {}, [], set()
    for aircraft, kind, value, at, sequence in db.execute("""
        SELECT entity_key, kind, event_value, effective_at, sequence_id
        FROM known WHERE kind <> 'part' ORDER BY effective_at, sequence_id
    """):
        if kind in ("open_job", "start_job", "complete_job"):
            check(value in jobs and jobs[value].aircraft == aircraft, "SOI identity")
            if kind == "open_job":
                check(
                    value not in opened,
                    "Repeated opening requires private reopen rules",
                )
                opened.add(value)
            elif kind == "start_job":
                check(
                    value in opened and value not in started,
                    "Missing opening or repeated start",
                )
                started[value] = at
                continue
            else:
                check(
                    value in started and value not in completed,
                    "Missing start or repeated completion",
                )
                completed[value] = (started[value], at)
        events.append(Event(instant(at), sequence, aircraft, kind, value))
    check(opened == jobs.keys(), "Staged job census")
    check(
        started.keys() == completed.keys(),
        "In-progress SOIs require private remaining-work rules",
    )
    return evaluate(events, instant(cut), SITE), completed


def calendar(cut):
    # A finite, explicitly synthetic rotation in January and February.
    # Three people yield two active seats under the 85% rule. One is already
    # committed outside FGI. The bench becomes available in the second slot.
    for shift in range(65):
        t = cut + 480 * shift
        rotation = ((t - NIGHT) // 480) % 3
        roster = {
            name: Person(
                "work",
                t,
                t + 480,
                team="shop",
                bemsid="SIM-" + name,
                holdings=(Holding("fixture", t, t + 480),),
            )
            for name in (
                f"external-{rotation}",
                f"tech-{rotation}",
                f"reserve-{rotation}",
            )
        }
        for i in range(3):
            start = t + 15 + 75 * i
            yield Slot(
                start,
                start + 75,
                shift,
                frozenset("ABCD"),
                roster,
                {"bench": int(i > 0)},
                external=((f"external-{rotation}", "C"),),
            )


def read(db, cut):
    stage(db, cut)
    parents, jobs, index = {}, {}, {}
    for parent, child in db.execute(
        "SELECT parent,child FROM links ORDER BY child,parent"
    ):
        edges = parents.setdefault(child, [])
        check(Edge(parent) not in edges, "Duplicate link")
        edges.append(Edge(parent))
    for key, line, raw_soi, aircraft, minutes in db.execute(
        "SELECT job_key, line_number, soi, aircraft, minutes FROM staged_jobs ORDER BY job_key"
    ):
        check(all((key, line, raw_soi, aircraft)), "Missing job identity")
        jobs[key] = Job(
            aircraft,
            minutes,
            parents=tuple(parents.get(key, ())),
            team="shop",
            requirements=(("fixture",),),
            tool="bench",
        )
        # The solver index uses globally unique job keys. Raw SOIs may repeat.
        index[key] = Operation(line, key)
    check(
        all(
            child in jobs and all(e.parent in jobs for e in edges)
            for child, edges in parents.items()
        ),
        "Unknown link endpoint",
    )
    rows, completed = anchored_history(db, cut, jobs)
    material = []
    for (
        key,
        owner,
        aircraft,
        impact,
        line,
        part,
        ecd,
        actual,
        recorded,
        effective,
    ) in db.execute("""
        SELECT j.job_key, j.aircraft, i.aircraft, i.impact_id, i.line_number,
               i.part_number, i.ecd, i.actual_arrival, i.recorded_at, i.effective_at
        FROM staged_impacts i JOIN staged_jobs j USING (line_number, soi)
        ORDER BY i.impact_id
    """):
        check(owner == aircraft, "ETRAC owner mismatch")
        check(
            actual is None or type(actual) is int,
            "Expected whole minutes for actual arrival",
        )
        material.append(
            dict(
                etrac_id=impact,
                soi=key,
                line_number=line,
                part_number=part,
                ecd=ecd,
                actual_arrival=stamp(actual) if actual is not None else None,
                effective_at=stamp(effective),
                recorded_at=stamp(recorded),
            )
        )
    rules = {r.aircraft: Rule(((0, 1), (480, 3)), "release") for r in rows}
    case = Case(rows, jobs, tuple(calendar(cut)), cut, SITE, rules, completed=completed)
    return case, material, index


def replay(db, cut):
    case, material, index = read(db, cut)
    check_links(case)
    outcome = schedule(case, "baseline", material=material, index=index)
    checked = outcome.checked
    check_schedule(checked.projection.physical, checked.firm)
    check_schedule(checked.projection.expected, checked.forecast)
    return outcome


def dispatch(checked):
    first = checked.projection.physical.slots[0]
    starts = {
        s.start for s in checked.projection.physical.slots if s.shift == first.shift
    }
    return [b.key for b in checked.firm.work if b.start in starts]


def prove():
    """Stop on a scope, forecast or physical dispatch discrepancy."""
    with closing(sqlite3.connect(":memory:")) as db:
        seed(db)
        for cut, expected, firm, projected in (
            (NIGHT, "A", ["A-01"], ["A-01"]),
            (MORNING, "B", [], ["B-01", "B-02"]),
            (AFTERNOON, "B", ["B-01", "B-02"], ["B-01", "B-02"]),
        ):
            result = replay(db, cut)
            check(result.publishable, "Incomplete synthetic forecast")
            checked = result.checked
            states = {r.aircraft: r for r in checked.projection.physical.rows}
            check(
                [a for a, r in states.items() if r.status == "in_scope"] == [expected],
                "Scope",
            )
            check(states["D"].status == "unknown_date", "Unknown goal")
            check(
                states["B"].active_constraints == (("review",) if cut == NIGHT else ()),
                "Hold history",
            )
            check(dispatch(checked) == firm, "Physical dispatch")
            check(
                [b.key for b in checked.forecast.work] == projected, "Projected order"
            )
            (part,) = checked.projection.parts
            if cut == MORNING:
                check(
                    part.capped
                    and part.used == cut + 21 * 1440
                    and part.actual_arrival is None,
                    "Three-week forecast",
                )
                check(checked.forecast.work[0].start >= part.used, "ECD release")
            if cut == AFTERNOON:
                check(
                    not part.restricted and part.actual_arrival == stamp(MORNING - 60),
                    "Actual arrival",
                )
            label = credit(instant(cut), SITE)
            yield (
                f"{local(cut, SITE):%Y-%m-%d %H:%M} ET | credit {label['credit_date']} "
                f"shift {label['shift_number']} | eligible {expected} | "
                f"dispatch {', '.join(firm) or 'none'} | forecast {', '.join(projected)} "
                f"| cost {checked.forecast.total} | D missing goal"
            )


if __name__ == "__main__":
    for proof in prove():
        print("PASS", proof)
