"""Additional synthetic planning inputs for the forward-arrival replay only.

The original six-method physical study and its source hashes are unchanged.
This separate source models a second late part, supplier revision, actual
arrivals and independent review estimates. No future revision enters an
earlier schedule.
"""

from dataclasses import asdict, dataclass, replace
from datetime import timedelta
import json

from etrac import Operation, stamp
from fleet_intake import fingerprint, read as read_physical, require, staffing
from fleet_source import CAL, IMPACT, SCENES, ZONE, capture as capture_physical
from forward_projection import Projection, project
from forward_supply import ArrivalPolicy, Release, local
from workload import assemble, digest, encode

LONG = "A29-0141"
INDEX = {IMPACT: Operation("0013", IMPACT), LONG: Operation("0029", LONG)}
PAGE = 60


@dataclass(frozen=True)
class Cut:
    view: Projection
    evidence: object
    report: dict
    settings: dict


def supplement(physical):
    # This adapter is specific to the archived synthetic feed. Its earlier
    # 'received' event was an actual arrival at the event's effective time.
    material = []
    for old in physical:
        entry = old.copy()
        state = entry.pop("status")
        require(state in ("received", "open"), "Unknown historical material state")
        if state == "received":
            entry["actual_arrival"] = entry["effective_at"]
        material.append(entry)
    due = CAL.cutoff(2)
    for i, ecd in ((2, "2031-02-12"), (3, "2031-01-10"), (4, "2031-01-10")):
        at = CAL.cutoff(i)
        material.append(
            dict(
                etrac_id="SIM-LONG",
                part_number="SIM-VALVE",
                soi=LONG,
                part_name="Synthetic valve",
                line_number="0029",
                effective_at=stamp(at - 30),
                recorded_at=stamp(at - 15),
                need_at=stamp(due),
                ecd=ecd,
                actual_arrival=stamp(at - 30) if i == 4 else None,
            )
        )
    # Named estimates provided independently of any future clearance. The
    # stop itself remains in physical scope until an explicit removal.
    holds = (
        Release("A29", "open review", CAL.first - 30, CAL.cutoff(5)),
        Release("A01", "late stop", CAL.cutoff(3) - 5, CAL.cutoff(6)),
    )
    return dict(
        synthetic=True,
        material=material,
        holds=[asdict(r) for r in holds],
        policy=asdict(ArrivalPolicy()),
        future_roster="synthetic-rotation-v1",
    )


def capture(root, size, suite):
    base = capture_physical(root, size, suite)
    content = encode(
        supplement(json.loads((root / "assumptions.json").read_bytes())["material"])
    )
    (root / "forward.json").write_bytes(content)
    return dict(physical=base, forward=digest(content))


def identity(view, approval):
    return digest(
        encode(
            dict(
                physical=fingerprint(view.physical, approval),
                projected=fingerprint(view.expected, approval)
                if view.changed
                else None,
                parts=[asdict(p) for p in view.parts],
                holds=[asdict(r) for r in view.holds],
                policy=asdict(view.policy),
            )
        )
    )


def read(root, store, scene, source, mode):
    raw = read_physical(root, store, scene, source["physical"], mode)
    content = (root / "forward.json").read_bytes()
    require(digest(content) == source["forward"], "Changed forward source")
    extra = json.loads(content)
    require(
        extra["synthetic"] is True
        and extra["future_roster"] == "synthetic-rotation-v1",
        "Expected a declared synthetic roster",
    )
    view = project(
        raw.case,
        extra["material"],
        INDEX,
        (Release(**r) for r in extra["holds"]),
        policy=ArrivalPolicy(**extra["policy"]),
    )
    info = raw.report | dict(
        physical_normalized=raw.report["normalized"],
        normalized=identity(view, raw.evidence),
        arrivals=[asdict(p) for p in view.parts],
        releases=[asdict(r) for r in view.holds],
        arrival_policy=extra["policy"],
    )
    return Cut(
        view, raw.evidence, info, json.loads((root / "assumptions.json").read_bytes())
    )


def continuation(sample, scene):
    """Additional fully populated future calendars in the synthetic exercise.

    Issue a fresh rotation from the separate synthetic staffing specification
    for each page. Do not extend, copy or infer any individual's expired
    approvals. There is no such default for caller-supplied normalized cases.
    """
    c = sample.view.physical
    index = SCENES.index(scene)
    require(c.cutoff == CAL.cutoff(index) and c.zone == ZONE, "Wrong roster source")
    at = local(c.cutoff, ZONE)
    count = c.slots[-1].shift + 1
    while True:
        first = index + count
        # Generate known personnel, tools, external commitments and task
        # holdings for this rotation. Their timestamps refer to physical time.
        opening = int((at + timedelta(hours=count * 8)).timestamp() // 60)
        rotation = replace(CAL, first=opening - first * CAL.value)
        routine = assemble(opening, c.rows, c.jobs, c.completed, calendar=rotation)
        subset = replace(routine, slots=routine.slots[: PAGE * 3])
        additional = []
        for slot in staffing(subset, sample.settings, first):
            shift = count + slot.shift
            start = int((at + timedelta(hours=shift * 8)).timestamp() // 60)
            stop = int((at + timedelta(hours=(shift + 1) * 8)).timestamp() // 60)
            drift = start - (opening + slot.shift * CAL.value)
            # The third shift can be seven or nine physical hours.
            additional.append(
                replace(
                    slot,
                    shift=shift,
                    start=slot.start + drift,
                    end=min(slot.end + drift, stop),
                    last_start=min(slot.last_start + drift, stop - 1),
                )
            )
        yield tuple(additional)
        count += PAGE
