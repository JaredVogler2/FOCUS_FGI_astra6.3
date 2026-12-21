"""Synthetic Eastern factory snapshots. This module only produces source files.

No scheduler or eligibility implementation is used to generate expected scope.
Each scene is a full as-known source revision, so late facts appear only when
received. Times in the manifest are physical minutes, not reporting labels.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from random import Random
from zoneinfo import ZoneInfo

from etrac import stamp
from workload import SCENES, digest, encode, protected

ZONE = "America/New_York"
# The first two studies used the first five sources. Only C and D are
# set aside for the five-method comparison. Do not use them for tuning.
SUITES = {
    "development": 107,
    "heldout": 2713,
    "stress": 8617,
    "challenge_a": 31847,
    "challenge_b": 90713,
    "challenge_c": 143837,
    "challenge_d": 235831,
}
FRESH = ("challenge_c", "challenge_d")
SIZES = (9000, 18000, 50000)
FLEET = tuple(f"A{i:02}" for i in range(30))
IMPACT = "A13-0141"
INSPECTED = ("A06", "A21")
PREVIOUS = {"A28-0000", "A29-0000"}


@dataclass(frozen=True)
class Eastern:
    value: int = 480
    first: int = int(datetime(2031, 1, 1, 14, tzinfo=ZoneInfo(ZONE)).timestamp() // 60)
    rotations: int = 3
    mechanics: int = 146
    inspectors: int = 12

    def cutoff(self, i):
        return self.first + self.value * i

    def person(self, i, n):
        return f"P{200 * (i % self.rotations) + n:03}"


CAL = Eastern()


def pins(size, i):
    return tuple(b for t in range(i, len(SCENES)) for b in protected(size, t, CAL))


def shape(size):
    # A small aircraft will actually leave with no open work. Redistribute
    # its volume so the heavy cut still has exactly 60% baseline, 40% rework.
    cols = []
    for total, small in ((size * 3 // 5, 8), (size * 2 // 5, 4)):
        values = [total // 30 + (i < total % 30) for i in range(30)]
        extra = values[27] - small
        values[27] = small
        for n in range(extra):
            values[24 + n % 3] += 1
        # Heterogeneous work sizes, with groups of like-demand aircraft too.
        for i in [1, 2, 3, 4, 5, 6]:
            delta = values[i] // (4 if i < 4 else 6)
            if size >= 18000:
                values[i] -= delta
                values[i + 12] += delta
        cols.append(values)
    return dict(zip(FLEET, zip(*cols)))


def economics(rng):
    rules = {}
    for a in FLEET:
        # Both increasing and decreasing tiers, some outside the planning horizon.
        x = rng.randrange(800, 24000)
        y = x + rng.randrange(1200, 28000)
        z = y + rng.randrange(10000, 70000)
        rules[a] = {
            "curve": [
                (0, rng.randint(1, 12)),
                (x, rng.randint(1, 23)),
                (y, rng.randint(1, 28)),
                (z, rng.randint(1, 40)),
            ],
            "lag": rng.choice((0, 0, 45, 120)),
            "basis": "original_744",
            "day_offset": rng.choice((0, 1)),
            "minute_of_day": rng.choice((0, 840)),
        }
    return rules


def structure(*, restricted):
    """Extra synthetic simultaneous duties and a different staffing mix."""
    return dict(
        observations=[
            ["A07-0181", "A07-0182", "SAME"],
            ["A16-0181", "A16-0182", "OVERLAP"],
        ],
        joint_interval=100 if restricted else 0,
        stationed_from={"A15": CAL.cutoff(3)} if restricted else {},
    )


def supplements(seed):
    rng = Random(seed)
    terms = economics(rng)
    material = []
    for step, state in [(2, "open"), (4, "received")]:
        material.append(
            dict(
                etrac_id="SIM-IMPACT",
                part_number="SIM-PART",
                part_name="Synthetic fitting",
                line_number="0013",
                soi=IMPACT,
                status=state,
                effective_at=stamp(CAL.cutoff(step) - 45),
                recorded_at=stamp(CAL.cutoff(step) - 20),
                ecd=stamp(CAL.cutoff(2) + 60),
                need_at=stamp(CAL.cutoff(2)),
            )
        )
    approvals = []
    for i in range(3):
        for n in [*range(CAL.mechanics), *range(160, 166)]:
            role = "work" if n < CAL.mechanics else "specialist"
            for family in range(12):
                name = "SIM-" + CAL.person(i, n)
                if rng.randrange(23) == 0:
                    continue
                approvals.append(
                    [
                        name,
                        f"task-{family}",
                        role,
                        rng.randint(1, 5),
                        CAL.first - 5000,
                        CAL.first + 20000,
                        CAL.first - 120,
                        True,
                    ]
                )
                if rng.randrange(24) == 0:
                    approvals.append(
                        [
                            name,
                            f"task-{family}",
                            role,
                            1,
                            CAL.cutoff(3) - 5,
                            CAL.first + 20000,
                            CAL.cutoff(4),
                            False,
                        ]
                    )
    return dict(
        terms=terms,
        material=material,
        approvals=approvals,
        scarce=[rng.randrange(12, 80), rng.randint(13, 28)],
        tool_count=rng.randint(5, 10),
        family_offset=rng.randrange(12),
        # Synthetic station variants use different approved specialist tasks.
        specialist_tasks={a: rng.randrange(12) for a in FLEET},
        pattern=seed,
        inspection_events=inspection_events(),
        **(
            {"structure": structure(restricted=seed == SUITES["challenge_d"])}
            if seed in (SUITES["challenge_c"], SUITES["challenge_d"])
            else {}
        ),
    )


def inspection_events():
    result = []

    def add(i, kind, tag=None):
        result.append([kind, CAL.cutoff(i) - 30, len(result), tag])

    add(1, "started")
    for n in range(12):
        key = f"A06-CI-{n:02}"
        add(2, "issued", key)
        add(3 if n < 5 else 5, "resolved", key)
    add(4, "writeup_complete")
    add(6, "validation_passed")
    return result


def capture(root, size, suite):
    if size not in SIZES or suite not in SUITES:
        raise ValueError("Choose a defined workload")
    root.mkdir(parents=True, exist_ok=False)
    data = supplements(SUITES[suite])
    observations = {k for _, k, _ in data.get("structure", {}).get("observations", ())}
    supplement = encode(data)
    (root / "assumptions.json").write_bytes(supplement)
    groups = shape(size)
    raw = {a: [[], []] for a in FLEET}
    live = defaultdict(set)
    completed = set()
    changed = set()
    serial = 0
    first = {}

    def event(a, kind, value, when):
        nonlocal serial
        serial += 1
        changed.add(a)
        raw[a][1].append([when, serial, kind, value])
        if kind == "complete_job":
            live[a].remove(value)
            completed.add(value)
        elif kind == "open_job":
            live[a].add(value)

    for i, (a, (baseline, rework)) in enumerate(groups.items()):
        first[a] = "2031-01-02" if i >= 28 else f"2030-12-{31 - i % 4}"
        event(a, "scheduled_date", first[a], CAL.first - 5000)
        for n in range(baseline + rework):
            k = f"{a}-{n:04}"
            linked = i != 27 and n % 10 != 0 and n != 129
            variant = SUITES[suite] if suite != "development" else 0
            if variant and (n + variant + i) % 23 == 0:
                linked = False
            raw[a][0].append(
                [
                    k,
                    n >= baseline,
                    n % 20 == 19,
                    linked,
                    k not in observations and (n + variant) % 37 == 3,
                    (n + variant) % 61 == 2,
                    n % 97 == 4,
                ]
            )
            event(a, "open_job", k, CAL.first - 4900)
    for k in sorted(PREVIOUS):
        a = k[:3]
        event(a, "complete_job", k, CAL.first - 600)
        event(a, "add_constraint", "removed review", CAL.first - 500)
        event(a, "remove_constraint", "removed review", CAL.first - 320)
    event("A28", "actual_unload", "early", CAL.first - 40)
    event("A29", "add_constraint", "open review", CAL.first - 240)
    manifest = {}
    # Stage input checksums are independent of the implementation under test.
    checksums = {}
    locked = {b.key for b in pins(size, 0)}
    for i, scene in enumerate(SCENES):
        cut = CAL.cutoff(i)
        if i:
            for b in protected(size, i - 1, CAL):
                event("A00", "complete_job", b.key, b.start + 90)
        if i == 2:
            # Many newly confirmed roots, twelve rework closures and late baseline
            # discoveries. The latter balance the baseline completions as a group.
            for a, (nb, _) in groups.items():
                if a in {"A27", "A29"}:
                    continue
                for j, n in enumerate(
                    [
                        n
                        for n in range(10, nb, 10)
                        if f"{a}-{n:04}" not in locked
                        and (a not in INSPECTED or n >= 90)
                    ][:16]
                ):
                    event(a, "complete_job", f"{a}-{n:04}", cut - 350 + 110 * (j // 5))
            base_count = len(completed)
            for a in FLEET[9:21]:
                nb = groups[a][0]
                event(a, "complete_job", f"{a}-{(nb + 9) // 10 * 10:04}", cut - 75)
            for j in range(base_count):
                a = FLEET[j % 27]
                k = f"{a}-added-{j:04}"
                raw[a][0].append([k, False, False, False, False, False, False])
                event(a, "open_job", k, cut - 15)
        if i == 3:
            # Effective in the prior shift, first visible in this pull.
            event("A01", "add_constraint", "late stop", cut - CAL.value - 1)
            event("A02", "scheduled_date", "2031-01-04", cut - CAL.value - 1)
            event("A23", "scheduled_date", "", cut - 25)
        if i == 4:
            event("A01", "remove_constraint", "late stop", cut - 10)
            event("A29", "remove_constraint", "open review", cut - 10)
            event("A02", "scheduled_date", "2031-01-02", cut - 10)
            event("A23", "scheduled_date", first["A23"], cut - 10)
        if i == 6:
            for k in sorted(live["A27"]):
                event("A27", "complete_job", k, cut - 60)
        for a in sorted(changed):
            payload = encode(raw[a])
            manifest[a] = digest(payload)
            (root / manifest[a]).write_bytes(payload)
        changed.clear()
        output = encode([cut, manifest])
        (root / scene).write_bytes(output)
        truth = encode(
            dict(
                opened={a: digest(encode(sorted(live[a]))) for a in FLEET},
                completed=digest(encode(sorted(completed))),
                first=first,
            )
        )
        (root / f"truth-{scene}.json").write_bytes(truth)
        checksums[scene] = [digest(output), digest(truth)]
    receipts = dict(
        suite=suite, size=size, assumptions=digest(supplement), inputs=checksums
    )
    (root / "receipts.json").write_bytes(encode(receipts))
    return digest(encode(receipts))
