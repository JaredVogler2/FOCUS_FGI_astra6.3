"""Synthetic blocker review. The frozen plan and its raw comparison are read-only.

The service replays decisions by their recorded horizon, charges an eligible
miss at most once and derives every minute and owner from opening evidence.
Roles simulate independent desks. They are not authenticated identities.
"""

from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from functools import lru_cache
import json
import re
import sqlite3

from fleet_follow import context, opening
from fleet_intake import require
from fleet_results import UNITS, organization, pair, reporting_units, summarize
from fleet_source import SCENES
from management import aggregate, scope
from shift_cycle import compare
from worklog import Conflict, RECIPIENTS


ROUTES = {
    "missing": RECIPIENTS["Precedence"],
    "delay": RECIPIENTS["Precedence"],
    "material": ["Supply chain"],
    "inspection": ["Quality"],
    "tool": ["Tool support"],
    "access": ["Production support"],
}
LABELS = {
    "missing": "Missing precedence",
    "delay": "Unfinished predecessor",
    "material": "Part or kit unavailable",
    "inspection": "Inspection hold",
    "tool": "Tool unavailable",
    "access": "Access restriction",
}
INDEPENDENT = "Independent reviewer"
OWNER = "Predecessor team"
REPORTERS = ("Assigned mechanic", "Shift lead")
POLICY = "synthetic-whole-missed-soi-v1"
TIME = {s: i for i, s in enumerate(SCENES)}


def require_keys(obj, required, optional=()):
    require(
        isinstance(obj, dict)
        and set(required) <= obj.keys() <= set(required) | set(optional),
        "Missing or unexpected review field",
    )


def short(value, size=240):
    require(
        isinstance(value, str)
        and 0 < len(value.strip()) <= size
        and value.isprintable(),
        "Use a short, single-line synthetic reference or note",
    )
    return value.strip()


def scene_index(value):
    require(isinstance(value, str) and value in TIME, "Choose a measured cutoff")
    return TIME[value]


def before_or_same(key, jobs, target):
    """Reachability on all dependency types, including outside aircraft."""
    pending = [key]
    seen = set()
    while pending:
        node = pending.pop()
        if node == target:
            return True
        if node not in seen and node in jobs:
            seen.add(node)
            pending.extend(e.parent for e in jobs[node].parents)
    return False


@lru_cache(maxsize=10)
def assignment_index(model, scene):
    frozen = opening(model, scene)
    return {a.job: a for a in frozen.assignments}


@lru_cache(maxsize=10)
def closure(model, scene):
    pair(model, scene)  # Reconcile against the independently published receipt first.
    close = opening(model, SCENES[TIME[scene] + 1]).source
    observed = compare(opening(model, scene), close)
    return (
        {a["job"]: a["state"] for a in observed["outcomes"]},
        dict(close.open_work),
        {c.job: c for c in close.done},
    )


def owner(model, scene, job, team, aircraft):
    desk = dict(team=team, mbu=UNITS.get(team), aircraft=aircraft, superintendent=None)
    other = assignment_index(model, scene).get(job)
    if other:
        require(
            (team, aircraft) == (other.team, other.aircraft), "Conflicting work owner"
        )
        desk.update(organization(team, model.identity(scene)["shift_number"]))
    return desk


def prerequisite(model, scene, a, cause, ref):
    """A reported gap is distinct from an existing edge or a fabricated task."""
    if cause not in ("missing", "delay"):
        return None, None, ""
    require(ref != a.job, "An SOI cannot precede itself")
    graph = context(model, scene).case
    jobs = graph.jobs
    incoming = [e for e in jobs[a.job].parents if e.parent == ref]
    if cause == "delay":
        edges = [e for e in incoming if e.kind in ("FS", "AFTER") and e.lag >= 0]
        require(
            edges, "Choose a recorded finish prerequisite or report missing precedence"
        )
        lag = max(e.lag for e in edges)
    else:
        require(not incoming, "Already linked. Review the existing dependency instead")
        lag = 0
    if ref in graph.completed:
        return None, lag, "Predecessor was complete before the shift"
    if ref not in jobs or not graph.is_operation(ref):
        return (
            None,
            lag,
            "No matching opening SOI. Engineering must resolve the reference",
        )
    related = jobs[ref]
    desk = owner(model, scene, ref, related.team, related.aircraft)
    if cause == "missing":
        if before_or_same(ref, jobs, a.job):
            return desk, lag, "Proposed link would create a cycle. Review the network"
        if before_or_same(a.job, jobs, ref):
            return desk, lag, "Already connected through an earlier dependency"
    if not desk["team"] or not desk["mbu"]:
        return desk, lag, "Predecessor work owner is unknown"
    return desk, lag, ""


def release_evidence(model, scene, a, ref, aircraft, lag):
    _, pool, done = closure(model, scene)
    complete = done.get(ref)
    if complete is None:
        return "" if pool.get(ref) == aircraft else "Upstream outcome unresolved"
    if complete.aircraft != aircraft:
        return "Upstream aircraft mismatch"
    return (
        ""
        if complete.finished + lag > a.start
        else "Predecessor cleared by the planned start"
    )


class Review:
    def __init__(self, model):
        self.model = model
        self.cases = {}
        self.reports = set()
        self.approved = {}

    def report(self, number, event):
        require_keys(
            event,
            (
                "at",
                "action",
                "by",
                "opening",
                "plan",
                "job",
                "cause",
                "reference",
                "note",
            ),
        )
        scene = event["opening"]
        require(scene_index(scene) <= TIME[event["at"]], "Cannot report a future shift")
        require(
            event["plan"] == self.model.row(scene)["plan_id"], "Opening plan changed"
        )
        require(event["by"] in REPORTERS, "Choose a reporting role")
        cause = short(event["cause"], 20)
        require(cause in ROUTES, "Choose a supported blocker")
        job = short(event["job"], 80)
        a = assignment_index(self.model, scene).get(job)
        require(a, "Report against an SOI from the frozen dispatch list")
        ref = short(event["reference"], 80)
        require(
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./:-]*", ref),
            "Use an exact SOI or evidence ID",
        )
        unique = (scene, job, cause, ref.casefold())
        require(unique not in self.reports, "Already reported. Use the existing review")
        desk, lag, problem = prerequisite(self.model, scene, a, cause, ref)
        self.reports.add(unique)
        self.cases[number] = dict(
            id=number,
            opening=scene,
            plan=event["plan"],
            job=job,
            soi=a.source_soi or job,
            line=a.line_number,
            affected=owner(self.model, scene, a.job, a.team, a.aircraft),
            minutes=a.effort,
            reference=ref,
            source=desk,
            cause=cause,
            routed_to=list(ROUTES[cause]),
            decisions={},
            seen=False,
            resolution=None,
            history=[event],
            lag=lag,
            issue=problem,
        )

    def state(self, case, at):
        scene, job = case["opening"], case["job"]
        closed = TIME[scene] < TIME[at]
        outcome = closure(self.model, scene)[0][job] if closed else "Shift open"
        problem = case["issue"]
        if closed and not problem and case["source"]:
            a = assignment_index(self.model, scene)[job]
            problem = release_evidence(
                self.model,
                scene,
                a,
                case["reference"],
                case["source"]["aircraft"],
                case["lag"],
            )
        if outcome != "Still open":
            problem = (
                problem
                or {
                    "Shift open": "Wait for the adjacent closing snapshot",
                    "Unresolved": "Completion evidence is unresolved",
                    "Completed": "Completed work cannot receive relief",
                }[outcome]
            )
        key = scene, job
        if key in self.approved and self.approved[key] != case["id"]:
            problem = "This SOI already has approved relief"
        remaining = [d for d in case["routed_to"] if d not in case["decisions"]]
        if case["resolution"]:
            state = {"approve": "Approved", "deny": "Denied", "reverse": "Reversed"}[
                case["resolution"]
            ]
        elif "decline" in case["decisions"].values():
            state = "Declined"
        elif remaining:
            state = "In review"
        elif problem:
            state = "No relief"
        else:
            state = "Awaiting decision"
        return dict(
            status=state,
            outcome=outcome,
            reason=problem,
            pending=remaining,
            relieved=case["minutes"] if state == "Approved" else 0,
        )

    def apply(self, number, event):
        require(isinstance(event, dict), "Expected one review event")
        scene_index(event.get("at"))
        short(event.get("note"))
        action = short(event.get("action"), 24)
        if action == "report":
            return self.report(number, event)
        require_keys(event, ("at", "action", "by", "id", "note"))
        key = event["id"]
        require(type(key) is int and key in self.cases, "Unknown review")
        case = self.cases[key]
        by = short(event["by"], 64)
        live = self.state(case, event["at"])
        if action == "acknowledge":
            require(
                by == OWNER
                and case["source"]
                and case["source"]["team"]
                and not case["seen"],
                "No outstanding work owner acknowledgment",
            )
            case["seen"] = True
        elif action in ("confirm", "decline"):
            require(by in live["pending"], "Wrong group or review already recorded")
            case["decisions"][by] = action
        else:
            require(
                by == INDEPENDENT, "Only the independent review desk can decide relief"
            )
            k = case["opening"], case["job"]
            if action == "reverse":
                require(
                    self.approved.get(k) == key,
                    "Only an active approval can be reversed",
                )
                del self.approved[k]
            else:
                require(
                    action in ("approve", "deny")
                    and live["status"] == "Awaiting decision",
                    live["reason"]
                    or "Every required group must independently confirm the blocker",
                )
                if action == "approve":
                    self.approved[k] = key
            case["resolution"] = action
        case["history"].append(event)

    def minutes(self):
        amounts = Counter()
        for (scene, job), key in self.approved.items():
            a = assignment_index(self.model, scene)[job]
            require(
                a.effort == self.cases[key]["minutes"], "Relief changed after opening"
            )
            amounts[scene, a.team] += a.effort
        return amounts

    def queue(self, at, level, unit):
        units = [
            organization(t, self.model.identity(scene)["shift_number"])
            for scene in SCENES[: TIME[at] + 1]
            for t in UNITS
        ]
        member = scope(units, dict(level=level, unit=unit))
        rows = [
            v | self.state(v, at)
            for v in reversed(self.cases.values())
            if member(v["affected"])
        ]
        return dict(
            cases=rows, units=reporting_units(units), level=level, unit=unit
        ), member


def roster(model, at, scene, member, relief):
    """Find recorded prerequisites still blocking at the planned start.

    Only an adjacent closing snapshot can produce these review suggestions.
    A gap in the graph needs an explicit report. No suggestion grants relief.
    """
    closed = TIME[scene] < TIME[at]
    state = closure(model, scene)[0] if closed else {}
    ctx = context(model, scene)
    duties = assignment_index(model, scene)
    rows = []
    for a in duties.values():
        if not member(organization(a.team, model.identity(scene)["shift_number"])):
            continue
        status = state.get(a.job, "Shift open")
        candidates = []
        if closed and status == "Still open":
            for edge in ctx.case.jobs[a.job].parents:
                target = duties.get(edge.parent)
                if (
                    target
                    and edge.kind in ("FS", "AFTER")
                    and edge.lag >= 0
                    and not release_evidence(
                        model, scene, a, edge.parent, target.aircraft, edge.lag
                    )
                ):
                    candidates.append(dict(job=edge.parent, team=target.team))
        rows.append(
            dict(
                job=a.job,
                soi=a.source_soi or a.job,
                aircraft=a.aircraft,
                team=a.team,
                minutes=a.effort,
                outcome=status,
                protected=a.protected,
                delayed=candidates,
                start=a.public()["start"],
            )
        )
    score = None
    if closed:
        teams = [t for t in pair(model, scene)[0] if member(t)]
        adjusted = [
            t | dict(E=t["E"] + relief.get((scene, t["team"]), 0)) for t in teams
        ]
        score = dict(raw=aggregate(teams), adjusted=aggregate(adjusted))
    return dict(
        opening=scene,
        opening_id=model.row(scene)["plan_id"],
        closed=closed,
        score=score,
        duties=rows,
    )


def validate_history(events, horizon):
    require(type(events) is list, "Invalid synthetic review journal")
    previous = -1
    visible = []
    for event in events:
        require(isinstance(event, dict), "Invalid event")
        current = scene_index(event.get("at"))
        require(current >= previous, "Review history cannot be backdated")
        previous = current
        if current <= horizon:
            visible.append(event)
    return visible


def evaluate(model, payload, events, *, hosted):
    require_keys(
        payload,
        ("timeline", "scene", "plan_id"),
        ("opening", "level", "unit", "performance", "event", "version", "journal"),
    )
    at = payload["scene"]
    now = scene_index(at)
    identity = model.identity(at)
    if payload["plan_id"] != identity["plan_id"]:
        raise Conflict("Snapshot changed. Reload the shift.")
    visible = validate_history(events, now)
    review = Review(model)
    for index, event in enumerate(visible, 1):
        review.apply(index, event)
    appended = None
    if "event" in payload:
        new = payload["event"]
        require(
            isinstance(new, dict) and "at" not in new, "Use the selected review cutoff"
        )
        require("performance" not in payload, "Score reads cannot change a review")
        if len(visible) != len(events):
            raise Conflict("A later review exists. Choose the latest review cutoff.")
        if type(payload.get("version")) is not int or payload["version"] != len(
            visible
        ):
            raise Conflict("Review changed. Refresh the queue.")
        appended = new | dict(at=at)
        review.apply(len(visible) + 1, appended)
        if hosted:
            require(
                len(visible) < 48
                and len(json.dumps([*events, appended]).encode()) <= 12000,
                "This tab's synthetic review journal is full. Export and reset this trial.",
            )
    result = identity | dict(
        version=len(visible) + int(appended is not None),
        timeline=payload["timeline"],
        storage="tab" if hosted else "local",
        policy=POLICY,
        appended=appended,
    )
    relief = review.minutes()
    if "performance" in payload:
        query = payload["performance"]
        require(isinstance(query, dict), "Expected the closed result filters")
        require(
            not ({"opening", "level", "unit"} & payload.keys()),
            "Use one set of score filters",
        )
        raw = summarize(model, at, {}, query)["results"]
        adjusted = summarize(model, at, relief, query)["results"]
        return result | dict(raw=raw, adjusted=adjusted)
    default_opening = SCENES[max(0, now - 1)]
    if appended is not None:
        default_opening = (
            appended["opening"]
            if appended["action"] == "report"
            else review.cases[appended["id"]]["opening"]
        )
    scene = payload.get("opening", default_opening)
    require(scene_index(scene) <= now, "Choose a visible opening")
    level, unit = payload.get("level", "fgi"), payload.get("unit", "")
    require(isinstance(level, str) and isinstance(unit, str), "Invalid reporting unit")
    queue, member = review.queue(at, level, unit)
    return (
        result
        | queue
        | roster(model, at, scene, member, relief)
        | dict(
            labels=LABELS,
            routes=ROUTES,
            reporters=list(REPORTERS),
            owner_role=OWNER,
            reviewer=INDEPENDENT,
            openings=[
                dict(scene=s, **model.row(s)["credit"]) for s in SCENES[: now + 1]
            ],
        )
    )


def serve(payload, path=None):
    """Use site-local SQLite for a shared exercise, a bounded tab journal online."""
    require(isinstance(payload, dict), "Expected a synthetic review request")
    timeline = payload.get("timeline")
    require(timeline in ("outlook", "economics"), "Choose a fleet timeline")
    if timeline == "outlook":
        from forward_release import replay
    else:
        from fleet_release import replay
    model = replay()
    if path is None:
        events = payload.get("journal", [])
        require(
            isinstance(events, list)
            and len(events) <= 48
            and len(json.dumps(events).encode()) <= 12000,
            "Too many tab review events",
        )
        return evaluate(model, payload, events, hosted=True)
    require("journal" not in payload, "A local review uses its own recorded history")
    # Each experiment and selected method gets its own immutable scope.
    study = (
        model.run_info["implementation"]
        + "/"
        + model.selected
        + "/"
        + model.row(SCENES[0])["plan_id"]
    )
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS blocker_events
            (timeline TEXT NOT NULL, study TEXT NOT NULL, serial INTEGER NOT NULL,
            recorded_utc TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(timeline, study, serial))""")
        if "event" in payload:
            db.execute("BEGIN IMMEDIATE")
        events = []
        for serial, data in db.execute(
            "SELECT serial,payload FROM blocker_events WHERE timeline=? AND study=? ORDER BY serial",
            (timeline, study),
        ):
            require(serial == len(events) + 1, "Review log is incomplete")
            events.append(json.loads(data))
        result = evaluate(model, payload, events, hosted=False)
        if result["appended"] is not None:
            db.execute(
                "INSERT INTO blocker_events VALUES(?,?,?,?,?)",
                (
                    timeline,
                    study,
                    len(events) + 1,
                    datetime.now(timezone.utc).isoformat(),
                    json.dumps(result["appended"], sort_keys=True),
                ),
            )
        return result
