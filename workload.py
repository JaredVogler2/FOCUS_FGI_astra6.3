"""Deterministic local source simulator. Generation is outside the measured pull."""

import json
from datetime import datetime, timezone
from enum import IntEnum
from hashlib import sha256
from pathlib import Path

from model import Booking, Case, Edge, Holding, Job, PenaltyClock, Person, Rule, Slot

BASE = int(datetime(2031, 1, 1, 6, tzinfo=timezone.utc).timestamp() / 60)
SCENES = ("initial", "quiet", "busy", "late", "removal", "fallback", "recovery")


class Calendar(IntEnum):
    """Keep the original measured control and the three-shift exercise reproducible."""

    CONTROL = 720
    THREE_SHIFT = 480

    @property
    def first(self):
        # Begin the three-shift exercise at 14:00. The quiet cut is the 22:00 boundary.
        return BASE if self is Calendar.CONTROL else BASE + 480

    @property
    def mechanics(self):
        return 170 if self is Calendar.CONTROL else 146

    @property
    def inspectors(self):
        return 14 if self is Calendar.CONTROL else 12

    @property
    def rotations(self):
        return 1 if self is Calendar.CONTROL else 3

    def person(self, shift, seat):
        return f"P{200 * (shift % self.rotations) + seat:03}"

    def cutoff(self, index):
        return self.first + index * self.value


def digest(data):
    return sha256(data).hexdigest()


def encode(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def protected(size, shift, calendar=Calendar.CONTROL):
    # Independent roots with distinct, preassigned people. The small fixture
    # uses a single pin if it lacks room for all 56 roots.
    count = (size + 29) // 30
    width = 8 if count > 570 else 1 if count > 80 else 0
    return [
        Booking(
            f"A00-{20 + 10 * (shift * width + h):04}",
            calendar.cutoff(shift) + 15,
            (calendar.person(shift, 1 + h),),
        )
        for h in range(width)
    ]


def capture(root, size=50000, calendar=Calendar.CONTROL):
    if not 30 <= size <= 50000 or size % 5:
        raise ValueError("choose a multiple of five from 30 to 50000")
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    groups = {f"A{i:02}": [] for i in range(30)}
    for i in range(size):
        groups[f"A{i % 30:02}"].append(i >= 3 * size // 5)
    manifest = {}
    histories = {}
    for i, (a, kinds) in enumerate(groups.items()):
        rows = []
        events = [[BASE - 3000, i, "scheduled_date", f"2030-12-{31 - i % 4}"]]
        for n, rework in enumerate(kinds):
            k = f"{a}-{n:04}"
            # Independent short work chains interleave across the fleet.
            rows.append(
                [
                    k,
                    rework,
                    n % 20 == 19,
                    n % 10 != 0,
                    n % 37 == 3,
                    n % 61 == 2,
                    n % 97 == 4,
                ]
            )
            events.append([BASE - 2900, 100 + 30 * n + i, "open_job", k])
        histories[a] = [rows, events]
    for i, scene in enumerate(SCENES):
        cut = calendar.cutoff(i)
        changes = set(groups) if i == 0 else set()

        def event(a, kind, value, at=cut):
            changes.add(a)
            events = histories[a][1]
            events.append([at, 100000 + 30 * len(events) + int(a[1:]), kind, value])

        if i:
            for b in protected(size, i - 1, calendar):
                event("A00", "complete_job", b.key, b.start + 90)
        if scene == "quiet":
            event("A29", "add_constraint", "review")
        if scene == "busy":
            for a, (rows, _) in histories.items():
                if a == "A29":
                    continue
                reserved = {
                    b.key
                    for shift in range(len(SCENES))
                    for b in protected(size, shift, calendar)
                }
                roots = [r for r in rows if not r[3] and r[0] not in reserved]
                for n, row in enumerate(roots[: min(16, len(rows) - 1)]):
                    finish = (
                        cut - 540 + 150 * (n // 5)
                        if calendar is Calendar.CONTROL
                        else cut - 360 + 110 * (n // 5)
                    )
                    event(a, "complete_job", row[0], finish)
        if scene == "late":
            event("A01", "add_constraint", "late stop", cut - calendar.value + 1)
            event("A02", "scheduled_date", "2030-12-24", BASE - 200)
        if scene == "removal":
            event("A01", "remove_constraint", "late stop")
            event("A29", "remove_constraint", "review")
        if scene == "fallback":
            event("A05", "add_constraint", "material review")
        for a in sorted(changes):
            raw = encode(histories[a])
            manifest[a] = digest(raw)
            (root / manifest[a]).write_bytes(raw)
        (root / scene).write_bytes(encode([cut, manifest]))


def normalize(a, raw):
    data, events = json.loads(raw)
    jobs = {}
    previous = None
    for k, rework, qa, linked, tool, part, extra in data:
        if k in jobs:
            raise ValueError("duplicate job")
        jobs[k] = Job(
            a,
            45 if qa else 90,
            ("qa",) if qa else ("work",) * (1 + extra),
            (Edge(previous),) if linked else (),
            ("stock",) if part else (),
            "kit" if tool else "",
            rework=rework,
            requirements=(("inspect", "alternate"),) if qa else (),
        )
        previous = k
    return jobs, events


def assemble(cut, rows, jobs, completed, locks=(), calendar=Calendar.CONTROL):
    slots = []
    allowed = frozenset(r.aircraft for r in rows)
    first = (cut - calendar.first) // calendar.value
    if calendar is Calendar.THREE_SHIFT and calendar.cutoff(first) != cut:
        raise ValueError("cut is off the three-shift calendar")
    for shift in range(160):

        def name(n):
            return calendar.person(first + shift, n)

        roster = {
            name(n): Person("work")
            if n < calendar.mechanics
            else Person(
                "qa", holdings=(Holding("inspect", cut, cut + 160 * calendar.value),)
            )
            for n in range(calendar.mechanics + calendar.inspectors)
        }
        for offset in [15, 165, 330]:
            t = cut + shift * calendar.value + offset
            slots.append(
                Slot(
                    t,
                    t + 120,
                    shift,
                    allowed,
                    roster,
                    {"kit": 8},
                    ((name(0), "outside"),) if offset == 15 else (),
                    cut + shift * calendar.value + 450,
                )
            )
    rules = {
        # The historical control priced the latest date. Keep that convention
        # explicit here only, so old receipts can still be independently read.
        r.aircraft: Rule(
            ((0, 1 + i % 7), (1440, 2 + i % 9)),
            "release",
            clock=PenaltyClock("current_744"),
        )
        for i, r in enumerate(rows)
    }
    return Case(
        rows,
        jobs,
        tuple(slots),
        cut,
        "UTC",
        rules,
        frozenset({"stock"}),
        completed,
        tuple(locks),
    )
