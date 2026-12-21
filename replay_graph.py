"""Read-only projection of the exact normalized source used in a measured run.

The uncompressed bytes must hash to the existing input ID. This lets a mobile
read request avoid reconstructing 50,000 jobs and 160 rosters from event
history. Only normalized inputs are reused. Publication still checks both
plans and display from the original files. The read object has no calendar,
staffing, price rules or scheduling interface.
"""

from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import date
from functools import lru_cache
import gzip
import json
from pathlib import Path
from urllib.parse import unquote
import zlib

from fgi_scope import Result
from fleet_intake import require
from fleet_source import SCENES, ZONE
from inspections import Activity
from model import Edge, Job
from workload import digest, encode


ROOT = Path(__file__).parent / "evidence" / "job-network"
LIMIT = 64 * 1024 * 1024


@dataclass(frozen=True)
class Activities:
    revision: str
    activities: dict
    originals: dict = field(default_factory=dict)
    balances: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ReadGraph:
    cutoff: int
    zone: str
    rows: tuple
    jobs: dict
    receipts: frozenset
    completed: dict
    required_pairs: tuple
    inspections: Activities

    def is_operation(self, key):
        return key not in self.inspections.activities


def encode_source(sample):
    """Reproduce the published fleet_intake.fingerprint byte contract.

    The benchmark and its hash function are frozen. This independent writer
    must therefore reproduce all sections, including those not shown online.
    """
    c = sample.case
    initial = [
        [c.cutoff, c.zone, c.inspections.revision, c.completed, sorted(c.receipts)],
        [
            [
                r.aircraft,
                str(r.scheduled_date),
                str(r.first_scheduled_date),
                r.status,
                r.open_jobs,
                r.active_constraints,
            ]
            for r in c.rows
        ],
        [asdict(b) for b in c.locks],
    ]
    if c.required_pairs:
        initial.append(c.required_pairs)
    initial.append({a: asdict(rule) for a, rule in c.rules.items()})
    initial.append(
        [
            [
                key,
                j.aircraft,
                j.minutes,
                j.roles,
                j.team,
                j.parts,
                j.requirements,
                j.earliest,
                j.latest,
                j.hold,
                j.tool,
                j.rework,
                [(e.parent, e.kind, e.lag) for e in j.parents],
            ]
            for key, j in sorted(c.jobs.items())
        ]
    )
    payload = bytearray()

    def write(value):
        payload.extend(encode(value))
        payload.extend(b"\n")

    for group in initial:
        write(group)
    for s in c.slots:
        crew = [
            [
                k,
                v.pool,
                v.bemsid,
                v.team,
                v.budget,
                v.valid_from,
                v.valid_until,
                [(q.name, q.start, q.end, q.active) for q in v.holdings],
            ]
            for k, v in s.roster.items()
        ]
        write(
            [
                s.shift,
                s.start,
                s.end,
                sorted(s.allowed),
                s.tools,
                s.external,
                s.last_start,
                crew,
            ]
        )
    write(sample.evidence.families)
    write([asdict(x) for _, x in sorted(sample.evidence.latest.items())])
    require(
        len(payload) <= LIMIT and digest(payload) == sample.report["normalized"],
        "Network does not recreate original source",
    )
    return bytes(payload)


def parse_day(s):
    return None if s == "None" else date.fromisoformat(s)


def load_graph(data, expected):
    """Authenticate the entire canonical stream before parsing its network."""
    require(len(data) <= LIMIT and digest(data) == expected, "Wrong network source")
    lines = data.split(b"\n", 6)
    cutoff, zone, revision, completed, materials = json.loads(lines[0])
    rows = tuple(
        Result(
            a, parse_day(scheduled), tuple(keys), tuple(holds), status, parse_day(first)
        )
        for a, scheduled, first, status, keys, holds in json.loads(lines[1])
    )
    paired = lines[3].startswith(b"[")
    pairs = tuple(map(tuple, json.loads(lines[3]))) if paired else ()
    activities = {}
    jobs = {}
    for (
        key,
        a,
        duration,
        roles,
        team,
        parts,
        groups,
        earliest,
        latest,
        hold,
        tool,
        rework,
        parents,
    ) in json.loads(lines[4 + int(paired)]):
        jobs[key] = Job(
            a,
            duration,
            tuple(roles),
            tuple(Edge(*e) for e in parents),
            tuple(parts),
            tool,
            earliest,
            latest,
            rework,
            hold,
            tuple(tuple(g) for g in groups) if groups is not None else None,
            team,
        )
        if key.startswith("~ci/"):
            _, base, phase, _index = key.split("/")
            require(
                phase in ("opening", "estimate", "revalidation"), "Unknown activity"
            )
            activities[key] = Activity(unquote(base), phase)
    return ReadGraph(
        cutoff,
        zone,
        rows,
        jobs,
        frozenset(materials),
        {k: tuple(v) for k, v in completed.items()},
        pairs,
        Activities(revision, activities),
    )


def verify_facts(c, g):
    """Field-by-field equality for all open and external jobs, not a sample."""
    require(
        all(
            getattr(c, field) == getattr(g, field)
            for field in (
                "cutoff",
                "zone",
                "rows",
                "jobs",
                "receipts",
                "completed",
                "required_pairs",
            )
        )
        and c.inspections.revision == g.inspections.revision
        and c.inspections.activities == g.inspections.activities,
        "Graph facts differ",
    )
    return Counter(a.phase for a in g.inspections.activities.values())


def file_for(home, scene):
    require(scene in SCENES, "Unknown scene")
    return home / (scene + ".jsonl.gz")


@lru_cache(maxsize=2)
def loaded(file, expected):
    with gzip.open(file, "rb") as reader:
        data = reader.read(LIMIT + 1)
    return load_graph(data, expected)


def restore_graph(replay, scene, frozen):
    """Recreate graph facts only when the exact physical input is present."""
    facts = replay.row(scene)["inputs"]
    forward = "physical_normalized" in facts
    physical = facts.get("physical_normalized", facts["normalized"])
    parent = replay.home.parent
    root = (parent.parent if forward else parent) / "job-network"
    if not root.is_dir():
        return None
    g = loaded(file_for(root, scene), physical)
    require(g.cutoff == frozen.source.at and g.zone == ZONE, "Different graph time")
    if forward:
        from forward_projection import material_case
        from forward_supply import Arrival

        g = material_case(
            g, tuple(Arrival(**a) for a in facts["arrivals"]), forecast=False
        )
    return g


def context_for(replay, scene, frozen):
    """Use only the selected, hash-checked forecast and its as-of graph."""
    from benchmark import restore
    from fleet_follow import index

    graph = restore_graph(replay, scene, frozen)
    if graph is None:
        return None
    plan = restore(replay.artifact(scene, "forecast.json"))
    pending = replay.pending[scene] if hasattr(replay, "pending") else frozenset()
    # The frozen source retains open work *before* 744, including unknown
    # dates. Forecast rows cover only admitted aircraft and include linked
    # inspection duties. Reconcile both independent populations exactly.
    current = {
        k: r.aircraft for r in graph.rows for k in r.open_jobs if graph.is_operation(k)
    }
    require(current == dict(frozen.source.open_work), "Wrong opening job or aircraft")
    admitted = {k for r in graph.rows if r.status == "in_scope" for k in r.open_jobs}
    placed = {b.key for b in plan.work}
    require(
        len(placed) == len(plan.work)
        and placed.isdisjoint(plan.blocked)
        and placed | set(plan.blocked) == admitted
        and pending <= placed,
        "Unmatched graph census",
    )
    ctx = index(
        graph, plan, frozen, replay.materials(graph.cutoff), conditional=pending
    )
    require(
        not ctx.commitments.intersection(pending)
        and all(
            ctx.bookings[x.job].start == x.start and ctx.bookings[x.job].crew == x.crew
            for x in frozen.assignments
        ),
        "Unmatched graph commitments",
    )
    return ctx


def cached(replay, scene, frozen):
    # A missing or damaged read optimization cannot authorize a stale result.
    # Reconstruct and verify from the original source through the ordinary path.
    import logging

    try:
        return context_for(replay, scene, frozen)
    except (OSError, ValueError, KeyError, TypeError, IndexError, EOFError, zlib.error):
        logging.getLogger(__name__).warning(
            "Rechecking source after rejected graph for %s", scene
        )
        return None
