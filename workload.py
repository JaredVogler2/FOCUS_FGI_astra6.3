"""Deterministic local source simulator. Generation is outside the measured pull."""

import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from model import Case, Edge, Holding, Job, Person, Rule, Slot

BASE = int(datetime(2031, 1, 1, 6, tzinfo=timezone.utc).timestamp() / 60)
SCENES = ("initial", "quiet", "busy", "late", "removal", "fallback", "recovery")


def digest(data):
    return sha256(data).hexdigest()


def encode(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def capture(root, size=50000):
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
        cut = BASE + i * 720
        changes = set(groups) if i == 0 else set()

        def event(a, kind, value, at=cut):
            changes.add(a)
            events = histories[a][1]
            events.append([at, 100000 + 30 * len(events) + int(a[1:]), kind, value])

        if i and len(histories["A00"][0]) > 80:
            event("A00", "complete_job", f"A00-{10 + i * 10:04}", cut - 500)
        if scene == "quiet":
            event("A29", "add_constraint", "review")
        if scene == "busy":
            for a, (rows, _) in histories.items():
                for row in rows[: min(16, len(rows) - 1)]:
                    event(a, "complete_job", row[0], cut - 60)
        if scene == "late":
            event("A01", "add_constraint", "late stop", BASE - 100)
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


def assemble(cut, rows, jobs, completed, locks=()):
    slots = []
    allowed = frozenset(r.aircraft for r in rows)
    for shift in range(160):
        roster = {
            f"P{n:03}": Person("work")
            if n < 170
            else Person("qa", holdings=(Holding("inspect", cut, cut + 160 * 720),))
            for n in range(184)
        }
        for offset in [15, 165, 330]:
            t = cut + shift * 720 + offset
            slots.append(
                Slot(
                    t,
                    t + 120,
                    shift,
                    allowed,
                    roster,
                    {"kit": 8},
                    (("P000", "outside"),) if offset == 15 else (),
                    cut + shift * 720 + 450,
                )
            )
    rules = {
        r.aircraft: Rule(((0, 1 + i % 7), (1440, 2 + i % 9)), "release")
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
