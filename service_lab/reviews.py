"""Apply scoped actions to the existing reason and relief policy."""

import json
import re

from etrac import minute, stamp
from fleet_claims import Review, assignment_index, TIME
from fleet_results import summarize, performance
from fleet_source import CAL
from workload import digest, encode

from .ledger import ensure, Ledger


def history(db, model, scene, at):
    review = Review(model)
    actors = {}
    last = 0
    for row in db.execute("""SELECT r.*,p.scene,p.kind,p.at published
            FROM reason_events r JOIN publications p ON p.epoch=r.epoch
            ORDER BY r.serial"""):
        raw = row["fact"]
        event = json.loads(raw)
        serial = row["serial"]
        ensure(
            digest(raw) == row["fingerprint"]
            and serial == last + 1
            and row["kind"] == "publish"
            and event["at"] == row["scene"]
            and row["published"] <= row["occurred"] <= at
            and TIME[event["at"]] <= TIME[scene],
            503,
            "invalid_history",
        )
        review.apply(serial, event)
        key = event.get("id", serial)
        ensure(
            row["team"] == review.cases[key]["affected"]["team"],
            503,
            "invalid_record_owner",
        )
        actors.setdefault(key, []).append(
            (row["actor"], row["occurred"], event["action"])
        )
        last = serial
    return review, actors, last


def list_cases(db, model, grant, scene, at, offset):
    review, actors, version = history(db, model, scene, at)
    visible = []
    for key, c in reversed(review.cases.items()):
        if not grant.sees(c):
            continue
        if len(visible) >= offset + 51:
            break
        live = review.state(c, scene)
        visible.append(
            dict(
                id=key,
                opening=c["opening"],
                job=c["job"],
                team=c["affected"]["team"],
                cause=c["cause"],
                routed_to=c["routed_to"],
                state=live["status"],
                reason=live["reason"],
                relieved=live["relieved"],
                reference=c["reference"],
                pending=live["pending"],
                history=[
                    dict(
                        by=e["by"],
                        action=e["action"],
                        note=e["note"],
                        recorded=stamp(observation[1]),
                        observed_minute=e.get("observed_minute"),
                        release=e.get("release"),
                    )
                    for e, observation in zip(c["history"], actors[key], strict=True)
                ],
            )
        )
    return dict(
        items=visible[offset : offset + 50],
        version=version,
        next_offset=offset + 50 if len(visible) > offset + 50 else None,
    )


def linked(db, model, grant, scene, at, view):
    """Attach scoped references to visible SOIs. Keep separate authorities for
    reported reasons, progress postings and the independent relief decision.
    """
    if view["panel"] not in ("overview", "interventions"):
        return
    review, _, version = history(db, model, scene, at)
    rows = view["priority"] if "priority" in view else view["page"]["items"]
    visible = {r["job"]: r for r in rows}
    for row in rows:
        row["reports"] = []
    for key, case in review.cases.items():
        if (
            case["opening"] != scene
            or case["job"] not in visible
            or not grant.sees(case)
        ):
            continue
        visible[case["job"]]["reports"].append(
            dict(
                id=key,
                cause=case["cause"],
                routed_to=case["routed_to"],
                state=review.state(case, scene)["status"],
            )
        )
    view["reason_version"] = version


def closed(db, model, grant, scene, at):
    review, _, _ = history(db, model, scene, at)
    if not TIME[scene]:
        return dict(original=None, adjusted=None)
    query = dict(level="team", unit=grant.team) if grant.team else {}
    raw = performance(model, scene, **query)
    adjusted = summarize(model, scene, review.minutes(), query)

    def summary(r):
        return dict(
            opening=r["closed_through"],
            score=r["results"]["score"],
            **{
                k: r["results"]["summary"][k]
                for k in ("planned", "B", "E", "P", "X", "S")
            },
        )

    return dict(original=summary(raw), adjusted=summary(adjusted))


def submit(db, model, row, grant, actor, command, at):
    """Request IDs are scoped to the trusted subject. Every retry rechecks access."""
    ensure(set(command) == {"epoch", "plan_id", "version", "key", "event"})
    key = command["key"]
    ensure(isinstance(key, str) and re.fullmatch(r"[a-zA-Z0-9_-]{8,100}", key))
    ensure(type(command["version"]) is int and command["version"] >= 0)
    ensure(
        type(command["epoch"]) is int
        and command["epoch"] == row["epoch"]
        and command["plan_id"] == row["plan"],
        409,
        "publication_changed",
    )
    scene = row["scene"]
    review, actors, version = history(db, model, scene, at)
    event = command["event"]
    ensure(
        isinstance(event, dict)
        and type(event.get("action")) is str
        and isinstance(event.get("note"), str)
    )
    action = event["action"]
    allowed = {"action", "note"}
    if action == "report":
        allowed.update(
            ("job", "cause", "reference", "release", "observed_minute", "opening")
        )
        ensure(type(event.get("job")) is str and type(event.get("cause")) is str)
        case = None
        opening = event.get("opening", scene)
        ensure(
            type(opening) is str and opening in TIME and TIME[opening] <= TIME[scene]
        )
        original = db.execute(
            """SELECT * FROM publications WHERE scene=?
                      ORDER BY epoch DESC LIMIT 1""",
            (opening,),
        ).fetchone()
        ensure(original and original["kind"] == "publish", 409, "opening_unavailable")
        original_doc = Ledger.load(original)
        ensure(
            original_doc["identity"] == model.identity(opening), 409, "opening_changed"
        )
        job = event["job"]
    else:
        allowed.update(("id", "release"))
        if action == "observe":
            allowed.add("observed_minute")
        item = event.get("id")
        ensure(type(item) is int)
        case = review.cases.get(item)
        ensure(case and grant.sees(case), 403, "case_forbidden")
        opening, job = case["opening"], case["job"]
    ensure(event.keys() <= allowed)
    by = grant.actor(action, case)
    if action in ("observe", "report"):
        assignment = assignment_index(model, opening).get(job)
        ensure(assignment and grant.can_report(assignment), 403, "assignment_required")
        if "observed_minute" in event:
            observed = event["observed_minute"]
            ensure(
                type(observed) is int
                and 0 <= observed < CAL.value
                and minute(model.row(opening)["cutoff"]) + observed <= at,
                409,
                "future_observation",
            )
    request_hash = digest(encode(command))
    existing = db.execute(
        "SELECT * FROM reason_events WHERE actor=? AND request_id=?", (actor, key)
    ).fetchone()
    if existing:
        ensure(existing["command_hash"] == request_hash, 409, "idempotency_conflict")
        return dict(serial=existing["serial"], version=version, replayed=True)
    if case and action in ("approve", "deny", "reverse", "confirm", "decline"):
        # An earlier grant to the same person may have changed. Retain actor
        # identity as well as the immutable role used for the original act.
        prohibited = {"report", "observe", "confirm", "decline", "acknowledge"}
        ensure(
            not any(
                subject == actor and verb in prohibited
                for subject, _, verb in actors[case["id"]]
            ),
            403,
            "independent_actor_required",
        )
    ensure(version == command["version"], 409, "review_changed")
    fact = dict(event, at=scene, by=by)
    if action == "report":
        fact.update(opening=opening, plan=original["plan"])
        fact.setdefault("reference", "")
    if grant.bemsid:
        fact.update(person=grant.bemsid)
    review.apply(version + 1, fact)
    target = review.cases[fact.get("id", version + 1)]
    serial = Ledger.append_reason(
        db, actor, key, request_hash, row["epoch"], at, target["affected"]["team"], fact
    )
    ensure(serial == version + 1, 503, "history_conflict")
    return dict(serial=serial, version=serial, replayed=False)
