"""Rebuild one training window and verify each shortlisted option in isolation.

Uses only synthetic, hash-checked source facts and immutable released bookings.
Recheck the risk arithmetic with a forward time propagation independent of
the reverse graph used online. No alternatives are published as a dispatch.
"""

import argparse
from collections import defaultdict, deque
from dataclasses import replace
from datetime import datetime, time, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from benchmark import restore
from fleet_intake import require
from fleet_source import CAL, SCENES, ZONE
from fleet_training import training, WINDOWS
from model import Holding
from refresh import Store
from verify import verify


def scenario(c, p, seat, person, certificate):
    work = {b.key: b for b in p.work}
    slot = {s.start: s for s in c.slots}
    job = work[seat["job"]]
    s = slot[job.start]
    [name] = [n for n, m in s.roster.items() if m.bemsid == person]
    current = s.roster[name]
    outgoing = job.crew[seat["position"]]
    require(
        name not in job.crew and c.is_operation(job.key),
        "Invalid incoming person or appointment",
    )
    changed = {
        job.key: replace(
            job, crew=tuple(name if n == outgoing else n for n in job.crew)
        )
    }
    if seat["exchange"]:
        other = work[seat["exchange"]]
        require(
            other.start == job.start
            and name in other.crew
            and c.is_operation(other.key),
            "Invalid exchange witness",
        )
        changed[other.key] = replace(
            other, crew=tuple(outgoing if n == name else n for n in other.crew)
        )
    for key in changed:
        require(
            set(c.jobs[key].roles).isdisjoint({"lead", "mentor", "observer"}),
            "Fixed role",
        )
    shadow = replace(p, work=[changed.get(b.key, b) for b in p.work])
    start = c.cutoff + s.shift * CAL.value
    granted = Holding(certificate, start, start + CAL.value)
    roster = s.roster | {name: replace(current, holdings=(*current.holdings, granted))}
    calendar = tuple(
        replace(slot, roster=roster) if slot.shift == s.shift else slot
        for slot in c.slots
    )
    return replace(c, slots=calendar), shadow


def forward(c, p):
    """Earliest starts under the same order after a single artificial slip."""
    booked = {b.key: b for b in p.work}
    paths = defaultdict(list)
    people = defaultdict(list)
    shifts = {s.start: s.shift for s in c.slots}
    for b in p.work:
        for worker in b.crew:
            people[shifts[b.start], worker].append((b.start, b.key))
        for link in c.jobs[b.key].parents:
            if link.parent not in booked:
                continue
            first = c.jobs[link.parent].minutes
            last = c.jobs[b.key].minutes
            separation = {
                "FS": first + link.lag,
                "SS": link.lag,
                "FF": first - last + link.lag,
                "SF": link.lag - last,
                "AFTER": first,
                "OVERLAP": 0,
                "SAME": 0,
            }[link.kind]
            paths[link.parent].append((b.key, separation))
            if link.kind in ("OVERLAP", "SAME"):
                paths[b.key].append(
                    (link.parent, 0 if link.kind == "SAME" else 1 - first)
                )
    for shifts_work in people.values():
        shifts_work.sort()
        for (_, a), (_, b) in zip(shifts_work, shifts_work[1:]):
            prev = c.jobs[a]
            paths[a].append(
                (b, prev.minutes + 15 * (prev.aircraft != c.jobs[b].aircraft))
            )
    origins = {}
    for r in c.rows:
        if r.status != "in_scope":
            continue
        clock = c.rules[r.aircraft].clock
        base = {
            "fixed": clock.anchor,
            "original_744": r.first_scheduled_date or r.scheduled_date,
            "current_744": r.scheduled_date,
        }[clock.basis]
        midnight = datetime.combine(base, time(), ZoneInfo(c.zone))
        origins[r.aircraft] = int(
            (
                midnight + timedelta(days=clock.day_offset, minutes=clock.minute_of_day)
            ).timestamp()
            // 60
        )

    def cost(key):
        queue = deque([key])
        moved = {key: booked[key].start + 480}
        end = p.finish.copy()
        while queue:
            node = queue.popleft()
            j = c.jobs[node]
            end[j.aircraft] = max(
                end[j.aircraft], moved[node] + j.minutes + c.rules[j.aircraft].lag
            )
            for target, delta in paths[node]:
                new = moved[node] + delta
                if new > moved.get(target, booked[target].start):
                    moved[target] = new
                    queue.append(target)
        total = 0
        for a, instant in end.items():
            minutes = max(0, instant - origins[a])
            for low, rate in reversed(c.rules[a].curve):
                total += max(0, minutes - low) * rate
                minutes = min(low, minutes)
        return total - p.total

    return cost


def check(model, scene, window, forward_mode):
    import fleet_intake
    import fleet_source
    import forward_source
    from forward_projection import check as physical_check

    directory = forward_source if forward_mode else fleet_source
    intake = forward_source if forward_mode else fleet_intake
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "source"
        require(
            directory.capture(root, model.size, model.suite) == model.source,
            "Different input stream",
        )
        sample = intake.read(root, Store(CAL, zone=ZONE), scene, model.source, "full")
    require(
        sample.report["normalized"] == model.row(scene)["inputs"]["normalized"],
        "Wrong opening",
    )
    base = restore(model.artifact(scene, "forecast.json"))
    if forward_mode:
        physical_check(sample.view, base)
        case = sample.view.expected
    else:
        case = sample.case
    verify(case, base)
    view = training(model, scene, window=window)
    price = forward(case, base) if base.total is not None else lambda key: None
    checked = 0
    rejected = 0
    exposures = {}
    for row in view["packages"]:
        for person in row["people"]:
            require(len(person["coverage"]) == person["options"], "Missing witness")
            if person["priority"] is None:
                continue
            for seat in person["coverage"]:
                for cert in person["learn"]:
                    new, shadow = scenario(case, base, seat, person["bemsid"], cert)
                    verify(new, shadow)
                    require(shadow.total == base.total, "Price changed")
                    checked += 1
                # Without a grant, the same roster exchange must fail.
                try:
                    verify(case, shadow)
                except ValueError as err:
                    require(str(err) == "certification", "Another constraint failed")
                    rejected += 1
                else:
                    raise AssertionError(
                        "Training benefit for someone already qualified"
                    )
        for record in row["examples"]:
            key = record["job"]
            if key not in exposures:
                exposures[key] = price(key)
            require(exposures[key] == record["slip_cost"], "Wrong propagated exposure")
        require(
            sum(t["additional"] for t in row["people"])
            == (row["new_coverage"] or row["potential"]),
            "Shortlist failed to reach a distinct target",
        )
    require(
        view["plan_id"] == model.row(scene)["plan_id"] and checked > 0 and rejected > 0,
        "Incomplete training test",
    )
    verify(case, base)
    print(
        "PASS",
        model.size,
        scene,
        window,
        "verified options",
        checked,
        "unqualified rejected",
        rejected,
        "job exposures",
        len(exposures),
        "complete price",
        view["complete_cost"],
        "summary",
        view["summary"],
        flush=True,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--pilot", type=Path)
    mode.add_argument("--control", action="store_true")
    cli.add_argument("--scene", choices=SCENES, default="busy")
    cli.add_argument("--window", choices=WINDOWS, default="day")
    args = cli.parse_args()
    if args.pilot:
        from experiments.outlook_pilot import pilot

        replay = pilot(args.pilot)
    elif args.control:
        import fleet_release

        replay = fleet_release.replay()
    else:
        import forward_release

        replay = forward_release.replay()
    check(replay, args.scene, args.window, not args.control)
