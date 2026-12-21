"""Synthetic blocker review. The frozen plan and its raw comparison are read-only.

The service replays decisions by their recorded horizon, charges an eligible
miss at most once and derives every minute and owner from opening evidence.
Roles simulate independent desks. They are not authenticated identities.
"""

from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
import json
import re
import sqlite3

from etrac import stamp
from fleet_follow import context, opening
from fleet_intake import require
from fleet_results import UNITS, organization, pair, reporting_units, summarize
from fleet_source import SCENES
from management import aggregate, scope
from model import Edge
from shift_cycle import compare
from worklog import Conflict, RECIPIENTS


ROUTES = {
    "missing": RECIPIENTS["Precedence"],
    "delay": RECIPIENTS["Precedence"],
    "material": ["Fulfillment"],
    "search": ["Fulfillment"],
    "other": ["Shift lead"],
    "inspection": ["Quality"],
    "tool": ["Tool support"],
    "access": ["Production support"],
}
LABELS = {
    "missing": "Missing precedence",
    "delay": "Recorded predecessor delay",
    "material": "Missing part or kit",
    "search": "Time spent searching",
    "other": "Other reason",
    "inspection": "Inspection hold",
    "tool": "Tool unavailable",
    "access": "Access restriction",
}
INDEPENDENT = "Independent reviewer"
OWNER = "Predecessor team"
REPORTERS = ("Assigned mechanic", "Shift lead", "Manager")
POLICY = "synthetic-miss-reasons-v2"
FEEDBACK_ONLY = {
    "missing": "Network feedback only. Missing precedence never excuses the assignment.",
    "material": "Fulfillment feedback only. Missing parts never excuse the assignment.",
    "search": "Fulfillment feedback only. Time spent searching never excuses the assignment.",
    "other": "Logged for follow-up only. No verified qualifying cause.",
}
RELEASE_CHECK = {
    "unknown": "Release not verified",
    "partial": "Partial release",
    "withheld": "Blocked throughout",
}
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
        and len(value) <= size
        and value.strip()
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
    if not ref:
        return None, lag, "Engineering must identify the predecessor SOI"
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

    def observation(self, number, event, scene, a, cause, position):
        """Attach evidence to an opening. Keep observation time separate from log order."""
        require(event["by"] in REPORTERS, "Choose a reporting role")
        minute = event.get("observed_minute")
        require(
            "observed_minute" not in event
            or (type(minute) is int and 0 <= minute < 480),
            "Use an observation time within the shift",
        )
        person = event.get("person")
        require(
            "person" not in event
            or (event["by"] == REPORTERS[0] and person in a.bemsids),
            "Only an assigned mechanic can be named on this SOI",
        )
        release = event.get("release", "unknown")
        require(
            isinstance(release, str)
            and release in RELEASE_CHECK
            and (cause in ("delay", "missing") or "release" not in event),
            "Invalid partial release observation",
        )
        return dict(
            serial=number,
            history_index=position,
            observed_at=None
            if minute is None
            else stamp(opening(self.model, scene).source.at + minute),
        )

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
            ("observed_minute", "person", "release"),
        )
        scene = event["opening"]
        require(scene_index(scene) <= TIME[event["at"]], "Cannot report a future shift")
        require(
            event["plan"] == self.model.row(scene)["plan_id"], "Opening plan changed"
        )
        cause = short(event["cause"], 20)
        require(cause in ROUTES, "Choose a supported blocker")
        job = short(event["job"], 80)
        a = assignment_index(self.model, scene).get(job)
        require(a, "Report against an SOI from the frozen dispatch list")
        note = self.observation(number, event, scene, a, cause, 0)
        ref = event["reference"]
        if ref != "" or cause not in FEEDBACK_ONLY:
            ref = short(ref, 80)
        require(
            ref == "" or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./:-]*", ref),
            "Use an exact SOI or evidence ID",
        )
        unique = (
            scene,
            job,
            cause,
            ref.casefold(),
            event.get("person") if cause in FEEDBACK_ONLY else None,
        )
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
            bemsids=list(a.bemsids),
            observed_at=note["observed_at"],
            observations=[note],
            credit_date=self.model.identity(scene)["credit_date"],
            shift_number=self.model.identity(scene)["shift_number"],
            release=event.get("release", "unknown"),
            checks={},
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
        recheck = False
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
        if case["cause"] in FEEDBACK_ONLY:
            problem = FEEDBACK_ONLY[case["cause"]] + (" " + problem if problem else "")
        elif case["cause"] == "delay":
            if any(event.get("release") == "partial" for event in case["history"]):
                problem = "A partial release was reported. Incomplete SOI status cannot prove a block."
                # A new note cannot silently rewrite a prior independent approval.
                # Flag the conflict for the independent desk until a reversal.
                recheck = case["resolution"] == "approve"
                if recheck:
                    problem += " Recheck the prior approval. Only an independent reversal restores the target."
            elif not problem:
                a = assignment_index(self.model, scene)[job]
                complete = closure(self.model, scene)[2].get(case["reference"])
                if complete and complete.finished + case["lag"] < a.end:
                    problem = "The predecessor cleared during the assignment. Full loss is unverified."
                elif any(
                    case["checks"].get(group) != "withheld" for group in ROUTES["delay"]
                ):
                    problem = "Both engineering groups must verify that prerequisite work was unavailable for the whole assignment."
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
        elif case["cause"] in FEEDBACK_ONLY:
            state = "Feedback only"
        elif problem:
            state = "No relief"
        else:
            state = "Awaiting decision"
        return dict(
            status=state,
            outcome=outcome,
            reason=problem,
            pending=remaining,
            recheck=recheck,
            relieved=case["minutes"] if state == "Approved" else 0,
        )

    def apply(self, number, event):
        require(isinstance(event, dict), "Expected one review event")
        scene_index(event.get("at"))
        short(event.get("note"))
        action = short(event.get("action"), 24)
        if action == "report":
            return self.report(number, event)
        require_keys(
            event,
            ("at", "action", "by", "id", "note"),
            ("release", "person", "observed_minute")
            if action == "observe"
            else ("release",),
        )
        key = event["id"]
        require(type(key) is int and key in self.cases, "Unknown review")
        case = self.cases[key]
        if action == "observe":
            scene = case["opening"]
            a = assignment_index(self.model, scene)[case["job"]]
            note = self.observation(
                number, event, scene, a, case["cause"], len(case["history"])
            )
            require(
                event not in case["history"],
                "This observation is already in the team log",
            )
            case["observations"].append(note)
            case["history"].append(event)
            return
        by = short(event["by"], 64)
        live = self.state(case, event["at"])
        if "release" in event:
            require(
                case["cause"] == "delay"
                and action == "confirm"
                and isinstance(event["release"], str)
                and event["release"] in RELEASE_CHECK,
                "Only a technical review of a recorded delay can check release evidence",
            )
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
            if case["cause"] == "delay" and action == "confirm":
                case["checks"][by] = event.get("release", "unknown")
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


def opening_parents(model, scene, duties):
    """Only immutable direct links for identifying possible delays at close.

    An explicit submission still checks the source graph, including upstream
    ownership, transitive relationships, eligibility and cycle detection.
    """
    from fleet_views import read

    view = read(model, scene)
    if view is None:
        jobs = context(model, scene).case.jobs
        return {key: jobs[key].parents for key in duties}
    require(duties.keys() == view.preferences.keys(), "Different frozen roster")
    parents = {}
    for key in duties:
        trace = view.links[key]
        require(
            trace["plan_id"] == model.row(scene)["plan_id"]
            and trace["node"]["job"] == key,
            "Different opening link",
        )
        parents[key] = tuple(
            Edge(link["job"], link["relation"], link["lag_minutes"])
            for link in trace["predecessors"]
        )
    return parents


def roster(model, at, scene, member, relief, cases):
    """Capture every miss and look for prerequisites open at the planned start.

    Only an adjacent closing snapshot can produce these review suggestions.
    A gap in the graph needs an explicit report. No suggestion grants relief.
    """
    closed = TIME[scene] < TIME[at]
    state = closure(model, scene)[0] if closed else {}
    # Only an observed miss needs the as-of graph here. An open shift uses
    # the frozen assignments and any submitted reports, never future signals.
    duties = assignment_index(model, scene)
    parents = opening_parents(model, scene, duties) if closed else {}
    reported = defaultdict(list)
    for c in cases:
        if c["opening"] == scene:
            reported[c["job"]].append(c["id"])
    rows = []
    for a in duties.values():
        if not member(organization(a.team, model.identity(scene)["shift_number"])):
            continue
        status = state.get(a.job, "Shift open")
        candidates = []
        if closed and status == "Still open":
            for edge in parents[a.job]:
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
                bemsids=list(a.bemsids),
                minutes=a.effort,
                outcome=status,
                reports=reported[a.job],
                protected=a.protected,
                delayed=candidates,
                start=a.public()["start"],
            )
        )
    score = None
    census = None
    if closed:
        teams = [t for t in pair(model, scene)[0] if member(t)]
        missed = [x for x in rows if x["outcome"] == "Still open"]
        unresolved = sum(x["outcome"] == "Unresolved" for x in rows)
        buckets = Counter()
        for item in missed:
            signal = bool(item["delayed"])
            manual = bool(item["reports"])
            # Capture the observed state even when nobody could identify a cause.
            item["capture"] = dict(
                at=model.row(SCENES[TIME[scene] + 1])["cutoff"],
                fact="SOI remained open at close",
            )
            item["reason_status"] = (
                "both"
                if signal and manual
                else "reported"
                if manual
                else "signal"
                if signal
                else "needed"
            )
            buckets[item["reason_status"]] += 1
        require(
            len({x["job"] for x in missed})
            == sum(buckets.values())
            == sum(t["planned"] - t["earned"] - t["unresolved"] for t in teams)
            and unresolved == sum(t["unresolved"] for t in teams),
            "Incomplete miss ledger",
        )
        census = dict(
            missed=len(missed),
            unresolved=unresolved,
            **{key: buckets[key] for key in ("both", "reported", "signal", "needed")},
        )
        adjusted = [
            t | dict(E=t["E"] + relief.get((scene, t["team"]), 0)) for t in teams
        ]
        score = dict(raw=aggregate(teams), adjusted=aggregate(adjusted))
    return dict(
        opening=scene,
        opening_id=model.row(scene)["plan_id"],
        closed=closed,
        score=score,
        miss_census=census,
        duties=rows,
    )


def handoff(model, raw, cases):
    """Reconcile unique missed assignments for the closed portion of a period.

    Match immutable assignment keys instead of report counts. A case can have
    many desk decisions and observations, and an SOI can recur next shift.
    Use the verified close only. Do not invoke six more graph reconstructions
    to guess whether a particular automatic capture is the root cause.
    """
    if raw is None:
        return None
    reported = {(c["opening"], c["job"]) for c in cases}
    shifts = []
    metrics = (
        "missed",
        "reported",
        "automatic_only",
        "automatic_only_minutes",
        "unresolved",
    )
    totals = {name: 0 for name in metrics}
    for row in raw["trend"]:
        if not row["selected"] or row["planned"] is None:
            continue
        scene = row["scene"]
        require(row["plan_id"] == model.row(scene)["plan_id"], "Handoff plan mismatch")
        outcomes = closure(model, scene)[0]
        counts = dict.fromkeys(metrics, 0)
        planned = earned = 0
        for a in assignment_index(model, scene).values():
            path = organization(a.team, row["shift_number"])
            if raw["level"] != "fgi" and path[raw["level"]] != raw["unit"]:
                continue
            planned += 1
            state = outcomes[a.job]
            if state == "Completed":
                earned += 1
            elif state == "Unresolved":
                counts["unresolved"] += 1
            else:
                require(state == "Still open", "Unknown close status")
                counts["missed"] += 1
                if (scene, a.job) in reported:
                    counts["reported"] += 1
                else:
                    counts["automatic_only"] += 1
                    counts["automatic_only_minutes"] += a.effort
        require(
            (planned, earned, counts["unresolved"])
            == (row["planned"], row["earned"], row["unresolved"])
            and planned - earned - counts["unresolved"]
            == counts["missed"]
            == counts["reported"] + counts["automatic_only"],
            "Handoff differs from scoped shift",
        )
        for name in metrics:
            totals[name] += counts[name]
        shifts.append(
            dict(
                scene=scene,
                plan_id=row["plan_id"],
                credit_date=row["credit_date"],
                shift_number=row["shift_number"],
                closed_at=row["closed_at"],
                **counts,
            )
        )
    summary = raw["summary"]
    if summary["planned"] is not None:
        require(
            summary["planned"] - summary["earned"] - summary["unresolved"]
            == totals["missed"]
            and summary["unresolved"] == totals["unresolved"],
            "Handoff differs from period",
        )
    return dict(**totals, shifts=shifts)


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
        rechecks = 0
        if raw:
            selected = {r["scene"] for r in raw["trend"] if r["selected"]}
            for key in review.approved.values():
                case = review.cases[key]
                if case["opening"] in selected and (
                    raw["level"] == "fgi"
                    or case["affected"][raw["level"]] == raw["unit"]
                ):
                    rechecks += int(review.state(case, at)["recheck"])
        return result | dict(
            raw=raw,
            adjusted=adjusted,
            rechecks=rechecks,
            handoff=handoff(model, raw, review.cases.values()),
        )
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
        | roster(model, at, scene, member, relief, queue["cases"])
        | dict(
            labels=LABELS,
            feedback_only=FEEDBACK_ONLY,
            release_checks=RELEASE_CHECK,
            routes=ROUTES,
            reporters=list(REPORTERS),
            owner_role=OWNER,
            reviewer=INDEPENDENT,
            openings=[
                dict(scene=s, **model.row(s)["credit"]) for s in SCENES[: now + 1]
            ],
        )
    )


def scores(params, path=None):
    """A read-only score request cannot supply events or expose the team log."""
    from fleet_results import FILTERS

    identity = ("timeline", "scene", "plan_id")
    require_keys(params, identity, FILTERS)
    payload = {k: params[k] for k in identity}
    payload["performance"] = {k: v for k, v in params.items() if k in FILTERS}
    return serve(payload, path, readonly=True)


def read_events(db, timeline, study):
    events = []
    for serial, data in db.execute(
        "SELECT serial,payload FROM blocker_events WHERE timeline=? AND study=? ORDER BY serial",
        (timeline, study),
    ):
        require(serial == len(events) + 1, "Review log is incomplete")
        events.append(json.loads(data))
    return events


def serve(payload, path=None, *, readonly=False):
    """Use site-local SQLite for a shared exercise, a bounded tab journal online."""
    require(isinstance(payload, dict), "Expected a synthetic review request")
    if readonly:
        require_keys(payload, ("timeline", "scene", "plan_id", "performance"))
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
        POLICY
        + "/"
        + model.run_info["implementation"]
        + "/"
        + model.selected
        + "/"
        + model.row(SCENES[0])["plan_id"]
    )
    if readonly:
        events = []
        if str(path) != ":memory:":
            # Archive already created the file. A GET cannot initialize a
            # journal, update a version, append a note, or acquire a write lock.
            uri = Path(path).resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as db:
                if db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='blocker_events'"
                ).fetchone():
                    events = read_events(db, timeline, study)
        return evaluate(model, payload, events, hosted=False)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS blocker_events
            (timeline TEXT NOT NULL, study TEXT NOT NULL, serial INTEGER NOT NULL,
            recorded_utc TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(timeline, study, serial))""")
        if "event" in payload:
            db.execute("BEGIN IMMEDIATE")
        events = read_events(db, timeline, study)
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
