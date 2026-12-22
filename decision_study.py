"""Create and independently replay paired, synthetic forecast alternatives offline.

Only a sparse change list and compact outcomes are shipped. The measured fleet
and opening assignments remain read-only, including in the counterfactuals.
"""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, asdict
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from benchmark import restore, capture_reference
from decision_repair import Neighborhood, NoRepair, expedited
from etrac import minute
from fleet_follow import opening
from fleet_intake import require
from fleet_source import CAL, SCENES, ZONE
from forward_delivery import evidence
from forward_projection import check
from forward_release import replay
from forward_source import capture, read
from forward_supply import on_date
from model import Booking, goal
from refresh import Store
from workload import digest, encode

FORMAT = 2
# Joint stress assumptions with explicit weights. No sampling or future source reads.
# Each path constrains the last eligible forecast SOI in the named category
# per aircraft unless it names a specific material impact.
PATHS = (
    ("plan", "Opening assumptions", 32, ()),
    ("work", "Assembly readiness +1 shift", 15, (("work", 1),)),
    ("qa", "Quality readiness +1 shift", 10, (("qa", 1),)),
    ("tool", "Tool readiness +2 shifts", 7, (("tool", 2),)),
    ("supplier", "Supplier dates without cap", 6, (("supplier", 0),)),
    ("repair", "Rework readiness +2 shifts", 8, (("rework", 2),)),
    ("final", "Last jobs +1 shift", 9, (("last", 1),)),
    ("mixed", "Assembly and quality +2 shifts", 7, (("work", 2), ("qa", 2))),
    (
        "severe",
        "Last jobs +3 shifts and supplier dates",
        6,
        (("last", 3), ("supplier", 0)),
    ),
)


@dataclass(frozen=True)
class Trial:
    name: str
    kind: str
    label: str
    gates: dict[str, int]
    weight: int = 0
    impact: str = ""
    parent: str = ""


def raw_date(p):
    return on_date(p.ecd, ZONE, 0) if len(p.ecd) == 10 else minute(p.ecd)


def categories(j):
    yield "last"
    if j.team in ("work", "qa"):
        yield j.team
    if j.rework:
        yield "rework"
    if j.tool:
        yield "tool"


def definitions(lab):
    """Select trials from the opening only. No successor cutoff data."""
    c = lab.view.expected
    last = {}
    for b in sorted(
        lab.plan.work, key=lambda b: (b.start + c.jobs[b.key].minutes, b.key)
    ):
        if b.key in lab.fixed or not c.is_operation(b.key):
            continue
        j = c.jobs[b.key]
        for category in categories(j):
            last[category, j.aircraft] = b
    supplier = {}
    for p in sorted(lab.view.parts, key=lambda x: x.impact):
        if not p.restricted or p.used is None or p.soi not in lab.booked:
            continue
        if p.capped:
            until = raw_date(p)
            supplier[p.soi] = max(supplier.get(p.soi, 0), until)
            yield Trial(
                "supplier-" + p.impact,
                "supplier",
                "Wait for original supplier ECD",
                {p.soi: until},
                impact=p.impact,
            )
        if p.used > c.cutoff:
            yield Trial(
                "expedite-" + p.impact,
                "expedite",
                "Bring this ECD forward to the cutoff",
                {p.soi: c.cutoff},
                impact=p.impact,
            )
        # Miss the actual booked opportunity, even when the ECD has ample slack.
        yield Trial(
            "late-" + p.impact,
            "part",
            "Part unavailable until one shift past the booking",
            {p.soi: lab.booked[p.soi].start + CAL.value},
            impact=p.impact,
        )
    for (category, a), b in sorted(last.items()):
        if category == "last":
            yield Trial(
                "soi-" + a,
                "job",
                "Last movable SOI delayed one shift",
                {b.key: b.start + CAL.value},
            )
        if category in ("qa", "work") and b != last["last", a]:
            yield Trial(
                category + "-" + a,
                "quality" if category == "qa" else "assembly",
                ("Inspection" if category == "qa" else "Assembly")
                + " SOI delayed one shift",
                {b.key: b.start + CAL.value},
            )
    # Look for handoffs from the current board to the first forecast shift.
    # Charge a delay to the named handoff only, never to a group of jobs.
    for team in ("work", "qa"):
        options = []
        for parent in lab.plan.work:
            if parent.start >= lab.until or not c.is_operation(parent.key):
                continue
            job = c.jobs[parent.key]
            if job.team != team:
                continue
            for k, edge in lab.children.get(parent.key, ()):
                b = lab.booked[k]
                if (
                    b.start >= lab.until
                    and k not in lab.fixed
                    and c.is_operation(k)
                    and edge.kind in ("AFTER", "FS")
                    and b.start < lab.until + CAL.value
                ):
                    options.append((b.start, -parent.start, parent.key, k))
        for _, __, parent, k in sorted(options):
            yield Trial(
                "handoff-" + k + "-" + parent,
                "handoff",
                "Miss the next handoff by one shift",
                {k: lab.booked[k].start + CAL.value},
                parent=parent,
            )
    require(
        sum(w for _, _, w, _ in PATHS) == 100,
        "Expected explicit synthetic path weights",
    )
    for name, label, weight, events in PATHS:
        gates = {}
        for category, shifts in events:
            changes = (
                supplier
                if category == "supplier"
                else {
                    b.key: b.start + CAL.value * shifts
                    for (group, _), b in last.items()
                    if group == category
                }
            )
            for key, at in changes.items():
                gates[key] = max(at, gates.get(key, 0))
        yield Trial(name, "path", label, dict(sorted(gates.items())), weight)


def fleets(before, after):
    """Price each affected aircraft once. Withhold the full delta on any gap."""
    require(
        before.finish.keys()
        == after.finish.keys()
        == before.penalties.keys()
        == after.penalties.keys(),
        "Different eligible aircraft",
    )

    def missing(p):
        return sorted(
            k for k, t in p.finish.items() if t is None or p.penalties[k] is None
        )

    left, right = missing(before), missing(after)
    covered = (
        left == right
        and len(left) < len(before.finish)
        and {a for a, t in before.finish.items() if t is None}
        == {a for a, t in after.finish.items() if t is None}
        and {a for a, p in before.penalties.items() if p is None}
        == {a for a, p in after.penalties.items() if p is None}
    )
    delta = (
        None
        if not covered
        else sum(
            after.penalties[a] - before.penalties[a]
            for a in before.penalties
            if a not in left
        )
    )
    return dict(
        before_unknown=left,
        after_unknown=right,
        comparable=covered,
        matched_delta=delta,
        fleet_delta=delta if not left and not right else None,
        forecast_total=after.total if not right else None,
    )


def evaluate(lab, trial, *, stored=None):
    earlier = trial.kind == "expedite"
    view = expedited(lab.view, trial.impact) if earlier else lab.view
    try:
        if stored is None or not stored["verified"]:
            moves = lab.solve(view, trial.gates, earlier=earlier)
        else:
            moves = {k: Booking(k, t, tuple(crew)) for k, t, crew in stored["changes"]}
            require(len(moves) == len(stored["changes"]), "Duplicated trial row")
        # A coding/integrity failure must stop the build. Only a bounded
        # search miss can be reported as an unavailable alternative.
        plan = lab.verify_patch(view, trial.gates, moves, earlier=earlier)
    except NoRepair as exc:
        return dict(
            **asdict(trial),
            verified=False,
            reason=str(exc),
            changes=[],
            finishes=None,
            prices=None,
            cost=None,
        )
    return dict(
        **asdict(trial),
        verified=True,
        reason=None,
        exchanges=len(moves.keys() - lab.successors(trial.gates)),
        changes=sorted((k, x.start, x.crew) for k, x in moves.items()),
        finishes=plan.finish,
        prices=plan.penalties,
        cost=fleets(lab.plan, plan),
    )


def analyze(model, source, scene, archive=None):
    entry = model.row(scene)
    sample = read(source, Store(CAL, zone=ZONE), scene, model.source, "full")
    plan = restore(model.artifact(scene, "forecast.json"))
    view = sample.view
    checked = check(view, plan)
    case = view.expected
    raw = sample.report
    require(
        checked.complete
        and raw["normalized"] == entry["inputs"]["normalized"]
        and raw["assumptions"] == entry["inputs"]["assumptions"]
        and checked.conditional == model.pending[scene]
        and evidence(checked) == entry["availability"]
        and plan.finish == entry["finishes"]
        and plan.penalties == entry["prices"]
        and capture_reference(
            view.physical,
            checked.firm,
            CAL.value,
            raw["normalized"],
            raw["assumptions"],
        )
        == opening(model, scene),
        "Trial source differs from the published schedule",
    )
    lab = Neighborhood(view, plan, CAL.value)
    trials = list(definitions(lab))
    keys = set().union(*(d.gates.keys() for d in trials))
    jobs = {}
    teams = {}
    for b in plan.work:
        if case.is_operation(b.key):
            job = case.jobs[b.key]
            teams.setdefault(job.team, Counter())[job.aircraft] += 1
    require(
        sum(sum(rows.values()) for rows in teams.values()) == entry["placed"],
        "Unexpected scheduled SOI count",
    )
    for k in sorted(keys):
        b = lab.booked[k]
        j = case.jobs[k]
        jobs[k] = dict(
            aircraft=j.aircraft,
            start=b.start,
            team=j.team,
            minutes=j.minutes,
            tool=j.tool or None,
            rework=j.rework,
            children=sum(case.is_operation(s) for s in lab.successors([k]) - {k}),
            conditional=k in checked.conditional,
        )
    require(len({t.name for t in trials}) == len(trials), "Duplicate trial")
    if archive is not None:
        require(len(archive["trials"]) == len(trials), "Missing scenario")
    results = []
    for i, t in enumerate(trials):
        start = monotonic()
        row = evaluate(lab, t, stored=None if archive is None else archive["trials"][i])
        if archive is not None:
            require(
                encode(row) == encode(archive["trials"][i]),
                "Scenario replay differs from saved witness",
            )
        print(
            scene,
            t.name,
            "weight",
            t.weight,
            "verified",
            row["verified"],
            "moves",
            len(row["changes"]),
            "delta",
            (row["cost"] or {}).get("fleet_delta"),
            row["reason"] or "",
            round(monotonic() - start, 3),
            flush=True,
        )
        results.append(row)
    require(all(t["verified"] for t in results if t["weight"]), "Unverified risk path")
    require(
        any(t["verified"] and t["kind"] == "job" for t in results),
        "No verifiable job effects",
    )
    stop = {
        r.aircraft: goal(r, case.zone, case.rules[r.aircraft].clock)
        if r.aircraft in case.rules
        else None
        for r in case.rows
        if r.status == "in_scope"
    }
    return dict(
        format=FORMAT,
        identity=model.identity(scene),
        inputs=digest(encode(entry)),
        jobs=jobs,
        teams=teams,
        parts={p.impact: asdict(p) for p in view.parts if p.soi in keys},
        target=stop,
        finish=plan.finish,
        price=plan.penalties,
        trials=results,
    )


def process(args):
    root, dest, scene, verify = args
    model = replay()
    output = dest / (scene + ".json.gz")
    archive = json.loads(gzip.decompress(output.read_bytes())) if verify else None
    data = analyze(model, root, scene, archive)
    if verify:
        require(encode(data) == encode(archive), "Different study")
    else:
        output.write_bytes(gzip.compress(encode(data), compresslevel=9, mtime=0))
    return (
        scene,
        digest(output.read_bytes()),
        Counter(t["kind"] for t in data["trials"]),
    )


def run(dest, scenes, verify=False, workers=1):
    require(
        1 <= workers <= 4 and scenes and len(set(scenes)) == len(scenes),
        "Invalid batch",
    )
    if not verify:
        dest.mkdir(parents=True, exist_ok=True)
    model = replay()
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "source"
        require(
            capture(root, model.size, model.suite) == model.source, "Source changed"
        )
        args = [(root, dest, s, verify) for s in scenes]
        with ProcessPoolExecutor(workers) as pool:
            for scene, sha, counts in pool.map(process, args):
                print("PASS", scene, sha, counts, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--verify", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--scenes", nargs="+", choices=SCENES, default=SCENES)
    a = p.parse_args()
    run(a.directory, a.scenes, a.verify, a.workers)
