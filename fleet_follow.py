"""As-of tracking and dependency evidence for the selected synthetic fleet plan.

All inputs come from the sealed case and verified artifacts. No replanning,
time editing, write-through or completion inference occurs on this read path.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from benchmark import capture_reference, restore as forecast
from etrac import Operation, materialize, stamp
from fleet_intake import require, read
from fleet_source import CAL, IMPACT, SCENES, ZONE, capture
from fleet_views import RECENT_CUTS
from model import Case, Plan
from refresh import Store
from shift_cycle import Frozen, compare, grade, track
from replay_graph import ReadGraph, cached
from verify import verify
from whole_soi import check_schedule


@dataclass(frozen=True)
class Context:
    case: Case | ReadGraph
    plan: Plan
    frozen: Frozen
    children: dict
    bookings: dict
    commitments: frozenset
    blockers: dict
    impacts: dict
    conditional: frozenset = frozenset()


def index(c, p, frozen, materials=(), *, conditional=frozenset()):
    """Index actual edges, including prerequisites outside the dispatch boundary."""
    check_schedule(c, p)
    children = defaultdict(list)
    visible = {r.aircraft for r in c.rows if r.status == "in_scope"}
    bookings = {b.key: b for b in p.work}
    commitments = frozenset(a.job for a in frozen.assignments)
    blockers = {}
    for job in sorted(set(bookings) | set(p.blocked)):
        if c.jobs[job].aircraft not in visible:
            raise ValueError("Dependency index outside eligible fleet")
        parents = []
        for edge in c.jobs[job].parents:
            children[edge.parent].append((job, edge))
            # A concurrency link does not require a predecessor completion.
            if (
                edge.kind in ("FS", "AFTER")
                and edge.lag >= 0
                and edge.parent in commitments
            ):
                parents.append(edge.parent)
        if job in commitments and parents:
            blockers[job] = tuple(parents)
    impacts = {}
    for item in materials:
        key = item["job"]
        require(
            item["id"] in c.jobs[key].parts
            and item["active"] == (item["id"] not in c.receipts),
            "ETRAC and SOI facts disagree",
        )
        impacts[key] = item["line_number"]
    return Context(
        c,
        p,
        frozen,
        dict(children),
        bookings,
        commitments,
        blockers,
        impacts,
        conditional,
    )


@lru_cache(maxsize=RECENT_CUTS)
def opening(replay, scene):
    from fleet_release import checked_dispatch

    frozen = checked_dispatch(replay.artifact(scene, "dispatch.json"))
    require(frozen.id == replay.row(scene)["plan_id"], "Unmatched shift plan")
    return frozen


_BUILD = Lock()


@lru_cache(maxsize=2)
def _context(replay, scene):
    """Recreate immutable facts on the first drill-down into this cutoff."""
    frozen = opening(replay, scene)
    loaded = cached(replay, scene, frozen)
    if loaded is not None:
        return loaded
    return from_source(replay, scene, frozen)


def from_source(replay, scene, frozen):
    """Rebuild from the original files and independently verify the plan."""
    row = replay.row(scene)
    if hasattr(replay, "reconstruct"):
        return replay.reconstruct(scene, frozen)
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "source"
        required = replay.source
        require(
            capture(root, replay.size, replay.suite) == required,
            "Synthetic source changed",
        )
        sample = read(root, Store(CAL, zone=ZONE), scene, required, "full")
    facts = sample.report
    require(
        facts["normalized"] == row["inputs"]["normalized"]
        and facts["assumptions"] == row["inputs"]["assumptions"],
        "Wrong cutoff context",
    )
    plan = forecast(replay.artifact(scene, "forecast.json"))
    verify(sample.case, plan)
    require(
        capture_reference(
            sample.case, plan, CAL.value, facts["normalized"], facts["assumptions"]
        )
        == frozen,
        "Plan changed on reconstruction",
    )
    impacts = materialize(
        replay.material,
        {IMPACT: Operation("0013", IMPACT)},
        sample.case.cutoff,
        zone=ZONE,
    )
    return index(sample.case, plan, frozen, impacts)


def context(replay, scene):
    # Several mobile requests for the same cut should pay for one rebuild.
    replay.row(scene)
    with _BUILD:
        return _context(replay, scene)


def labor_rows(
    frozen, at, closing, impacts, parents, *, team="", members=None, closure=None
):
    """Observe at a physical minute. Only the adjacent snapshot can be final."""
    require(frozen.source.at <= at <= frozen.until, "Outside this shift")
    require(closing is None or closing.at == frozen.until, "Non-adjacent evidence")
    all_teams = {a.team for a in frozen.assignments}
    require(not team or team in all_teams, "Unknown team")
    if members is None:
        members = {team} if team else all_teams
    require(
        members <= all_teams and (not team or members == {team}),
        "Unknown reporting team",
    )
    final = at == frozen.until
    score = None
    if final:
        require(closing is not None, "Next snapshot unavailable")
        result = compare(frozen, closing)
        if closure is not None:
            require(
                all(
                    result[k] == closure[k]
                    for k in (
                        "plan_id",
                        "planned",
                        "earned",
                        "still_open",
                        "unresolved",
                        "score",
                    )
                ),
                "Shift closure does not match the next receipt",
            )
        score = grade([t for t in result["teams"] if t["team"] in members])
        rows = [
            dict(r, due=True, reason=None, waiting_for=[], etracs=[])
            for r in result["outcomes"]
        ]
    else:
        # A completed-at time cannot backdate a report that first appeared
        # at the next pull. Never pass later observations into the tracker.
        events = (
            ()
            if closing is None
            else tuple(c for c in closing.done if c.observed <= at)
        )
        rows = track(frozen, at, events, (), impacts, parents)["rows"]
        for x in rows:
            if x["state"] == "Blocked" and not x["etracs"] and x["waiting_for"]:
                x.update(
                    state="Check predecessor",
                    reason="No confirmation for " + ", ".join(x["waiting_for"]),
                )
            elif x["state"] == "Overdue":
                x.update(
                    state="Due unconfirmed", reason="Check progress and posting time"
                )
    # Evaluate predecessor evidence across the full fleet before filtering.
    rows = [r for r in rows if r["team"] in members]
    known = {"Confirmed", "Completed"}
    return dict(
        closed=final,
        has_following=closing is not None,
        asof=stamp(at),
        elapsed=at - frozen.source.at,
        team=team or None,
        teams=sorted(all_teams),
        score=score,
        planned=len(rows),
        planned_minutes=sum(r["minutes"] for r in rows),
        due=sum(r["due"] for r in rows),
        due_unconfirmed=sum(r["due"] and r["state"] not in known for r in rows),
        confirmed=sum(r["state"] in known for r in rows),
        earned_minutes=sum(r["minutes"] for r in rows if r["state"] in known),
        states=dict(Counter(r["state"] for r in rows)),
        items=[
            {
                k: r[k]
                for k in (
                    "job",
                    "soi",
                    "line_number",
                    "aircraft",
                    "team",
                    "start",
                    "end",
                    "bemsids",
                    "protected",
                    "minutes",
                    "state",
                    "reason",
                    "waiting_for",
                    "etracs",
                    "finished",
                    "observed",
                    "due",
                )
            }
            for r in rows
        ],
    )


REVIEW = {"Blocked", "Check predecessor", "Due unconfirmed", "Still open", "Unresolved"}


def interventions(items, delay):
    """Rank checks only. The underlying plan, grade and economics are immutable.

    Known eight-hour exposures describe one aircraft milestone, not marginal
    savings for an individual job. Unknowns get explicit review within a tier.
    """

    def order(r):
        slack = r["slack_minutes"]
        exposure = r["delay_480"]
        return (
            not r["protected"],
            r["state"] != "Blocked",
            0
            if slack == 0
            else 1
            if slack is None
            else 2
            if slack < r["training_minutes"]
            else 3,
            exposure is not None,
            -exposure if exposure is not None else None,
            r["end"],
            r["job"],
        )

    for r in items:
        r.update(delay_480=delay[r["aircraft"]], review_order=None)
    queue = sorted((r for r in items if r["state"] in REVIEW), key=order)
    for rank, row in enumerate(queue, 1):
        row["review_order"] = rank
    return len(queue)


def delay_at_opening(replay, scene, aircraft):
    from fleet_release import exposure

    r = replay.row(scene)
    return {
        a: exposure(
            replay.terms[a], *r["inputs"]["anchor"][a], r["finishes"][a], r["prices"][a]
        )
        for a in aircraft
    }


def tracker(replay, scene, elapsed=360, team="", *, level="fgi", unit=""):
    from fleet_results import tracker_scope

    if (
        isinstance(elapsed, str)
        and elapsed.isascii()
        and elapsed.isdecimal()
        and len(elapsed) <= 3
    ):
        elapsed = int(elapsed)
    require(
        type(elapsed) is int and 0 <= elapsed <= CAL.value and isinstance(team, str),
        "Invalid shift query",
    )
    from fleet_views import read as opening_view

    # Reuse only facts fixed at the opening. Grade, observations, parts and
    # interventions are recomputed for the requested physical minute below.
    view = opening_view(replay, scene)
    if view is None:
        ctx = context(replay, scene)
        frozen, blockers = ctx.frozen, ctx.blockers
        choices = {
            r["job"]: r["preference"]
            for r in replay._items(scene)
            if r["status"] == "Committed"
        }
    else:
        frozen = opening(replay, scene)
        blockers, choices = view.blockers, view.preferences
        require(
            {a.job for a in frozen.assignments} == choices.keys(),
            "Tracker differs from frozen plan",
        )
    identity = replay.identity(scene)
    members, meta = tracker_scope(frozen, identity, team=team, level=level, unit=unit)
    i = SCENES.index(scene)
    next_scene = SCENES[i + 1] if i + 1 < len(SCENES) else None
    closing = opening(replay, next_scene).source if next_scene else None
    at = frozen.source.at + elapsed
    parts = replay.materials(at)
    ledger = labor_rows(
        frozen,
        at,
        closing,
        parts,
        blockers,
        team=meta["unit"] if meta["level"] == "team" else "",
        members=members,
        closure=replay.row(next_scene)["closure"]
        if next_scene and elapsed == CAL.value
        else None,
    )
    for r in ledger["items"]:
        choice = choices[r["job"]]
        r.update(
            slack_minutes=choice["slack_minutes"],
            training_minutes=choice["training_minutes"],
        )
    delay = delay_at_opening(replay, scene, {r["aircraft"] for r in ledger["items"]})
    ledger["to_review"] = interventions(ledger["items"], delay)
    if hasattr(replay, "live"):
        ledger["live_parts"] = replay.live(scene, at)
    return identity | meta | ledger


def describe(ctx, key):
    """One graph step, preserving the difference between a duty and an SOI."""
    from fleet_release import operation

    c = ctx.case
    j = c.jobs.get(key)
    if j is None:
        anchor = c.completed.get(key)
        return dict(
            job=key,
            aircraft=None,
            soi=None,
            line_number=None,
            phase=None,
            state="Confirmed completion" if anchor else "Missing fact",
            start=stamp(anchor[0]) if anchor else None,
            end=stamp(anchor[1]) if anchor else None,
        )
    activity = c.inspections.activities.get(key) if c.inspections else None
    identity = operation(activity.baseline if activity else key, j.aircraft)
    if key in ctx.impacts:
        identity.update(line_number=ctx.impacts[key])
    identity.update(job=key, phase=activity.phase if activity else None)
    b = ctx.bookings.get(key)
    start = end = None
    if b:
        start = b.start
        end = b.start + j.minutes
        state = "Committed" if key in ctx.commitments else "Forecast"
        if activity and start < ctx.frozen.until:
            state = "Inspection duty"
        if key in ctx.conditional:
            state = "Conditional forecast"
    elif key in c.completed:
        start, end = c.completed[key]
        state = "Confirmed completion"
    elif key in ctx.plan.blocked:
        state = "Blocked"
    else:
        state = "Outside dispatch"
    return identity | dict(
        state=state,
        start=stamp(start) if start is not None else None,
        end=stamp(end) if end is not None else None,
    )


def trace(ctx, key):
    """Read one real job or a referenced fact, plus immediately connected jobs."""
    if (
        not isinstance(key, str)
        or not key
        or len(key) > 150
        or key not in ctx.case.jobs
        or not (key in ctx.bookings or key in ctx.plan.blocked or key in ctx.children)
    ):
        raise ValueError("Choose an eligible job or its direct prerequisite")
    c = ctx.case
    job = c.jobs[key]

    def adjacent(k, edge):
        return describe(ctx, k) | dict(
            relation=edge.kind,
            lag_minutes=edge.lag,
            traversable=k in c.jobs
            and (k in ctx.bookings or k in ctx.plan.blocked or k in ctx.children),
        )

    row = next((r for r in c.rows if r.aircraft == job.aircraft), None)
    return dict(
        node=describe(ctx, key),
        minutes=job.minutes,
        team=job.team,
        tool=job.tool or None,
        roles=list(job.roles),
        requirements=None
        if job.requirements is None
        else [list(g) for g in job.requirements],
        holds=list(row.active_constraints if row else ())
        + (["Job hold"] if job.hold else []),
        parts=[dict(part=p, received=p in c.receipts) for p in job.parts],
        reason=ctx.plan.blocked.get(key),
        predecessors=[adjacent(e.parent, e) for e in job.parents],
        successors=[adjacent(k, e) for k, e in ctx.children.get(key, ())],
    )


def job(replay, scene, key):
    ctx = context(replay, scene)
    result = replay.identity(scene) | trace(ctx, key)
    if hasattr(replay, "conditions"):
        result["conditions"] = replay.conditions(scene, ctx, key)
    return result
