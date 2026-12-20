"""Run three successive synthetic eight-hour shifts across local midnight."""

from datetime import datetime, timedelta, timezone

from fgi_scope import Event, evaluate
from model import Case, Edge, Job, Person, Rule, Slot
from planner import decode, solve
from verify import verify

ZONE = "America/New_York"
ENTRY = datetime(2030, 1, 3, 5, tzinfo=timezone.utc)


def minute(dt):
    return int(dt.timestamp() // 60)


def example(n):
    cut = ENTRY + timedelta(hours=8 * n)
    history = []

    def add(h, a, kind, value):
        history.append(Event(ENTRY + timedelta(hours=h), len(history), a, kind, value))

    jobs = {
        "done": Job("A"),
        "a1": Job("A", parents=(Edge("done"),)),
        "a2": Job("A", parents=(Edge("a1"),)),
        "b": Job("B"),
        "c": Job("C"),
        "x": Job("X"),
        "u": Job("U"),
        "waiting": Job("C", parents=(Edge("x"),)),
    }
    for k, j in jobs.items():
        add(-24, j.aircraft, "open_job", k)
    for a, d in zip("ABCX", [3, 3, 3, 4]):
        add(-24, a, "scheduled_date", f"2030-01-0{d}")
    add(-23, "A", "actual_unload", "early")
    add(-20, "A", "add_constraint", "old")
    add(-18, "C", "add_constraint", "stop")
    add(-16, "A", "complete_job", "done")
    add(-12, "A", "remove_constraint", "old")
    add(-9, "B", "add_constraint", "review")
    add(0, "B", "remove_constraint", "review")
    add(8, "C", "remove_constraint", "stop")
    add(8, "A", "complete_job", "a1")
    rows = evaluate(history, cut, ZONE)
    roster = {"one": Person("work"), "two": Person("work")}
    slots = []
    for i in range(7):
        start = minute(cut) + 480 * i
        slots.append(
            Slot(
                start,
                start + 120,
                i,
                frozenset("ABCXU"),
                roster,
                external=(("one", "X"),) if n + i == 1 else (),
            )
        )
    rules = {a: Rule(((0, rate),), "release") for a, rate in zip("ABC", [10, 1, 2])}
    anchors = {"done": (minute(ENTRY) - 1050, minute(ENTRY) - 960)}
    if n == 1:
        anchors["a1"] = (minute(cut) - 90, minute(cut))
    return Case(rows, jobs, tuple(slots), minute(cut), ZONE, rules, completed=anchors)


if __name__ == "__main__":
    for n in [-1, 0, 1]:
        c = example(n)
        p = solve(c)
        verify(c, p)
        print(
            n, [(r.aircraft, r.status) for r in c.rows], p.work, p.blocked, p.penalties
        )
        if n == 0:
            other = decode(c, ["B", "A", "C"])
            verify(c, other)
            print("count-first", other.penalties)
