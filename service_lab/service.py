"""One policy boundary for REST, MCP and synchronous ACP in the private rehearsal."""

from dataclasses import dataclass
import re
import sqlite3
from types import MappingProxyType

from decision_service import get as decisions
from etrac import stamp
from fleet_explain import ID
from fleet_follow import opening
from workload import digest
import decision_explain

from .access import Grant, SUBJECT
from .ledger import Error, ensure
from .manifest import CONTRACT, current, last_verified
from . import reviews

OPERATIONS = {
    "status",
    "dispatch",
    "decisions",
    "changes",
    "audit",
    "reasons",
    "results",
    "submit",
    "guide",
}
CHANNELS = {"http", "acp", "mcp"}


@dataclass(frozen=True)
class Scope:
    user: str
    grant: Grant
    channel: str

    @property
    def limited(self):
        return self.channel != "http" or self.grant.role == "consumer"


def dispatch(model, scene, scope, aircraft=None):
    """The open board is a distinct artifact. No forecast-only SOI can be returned."""
    html = model.artifact(scene, "lead.html")
    row = model.row(scene)
    frozen = opening(model, scene)
    ensure(
        digest(html) == row["board"]
        and len(frozen.assignments) + len(frozen.appointments) == row["display_rows"]
        and not {a.job for a in frozen.assignments}.intersection(model.pending[scene]),
        503,
        "board_changed",
    )

    def select(items):
        for a in items:
            if aircraft and a["aircraft"] != aircraft:
                continue
            if scope.grant.team and a["team"] != scope.grant.team:
                continue
            if (
                scope.grant.role == "mechanic"
                and scope.grant.bemsid not in a["bemsids"]
            ):
                continue
            if scope.limited:
                a.pop("bemsids", None)
                a.pop("crew", None)
            yield a

    assignments = list(select(a.public() for a in frozen.assignments))
    appointments = list(select(a.public() for a in frozen.appointments))
    return dict(
        artifact="verified-opening",
        assignments=assignments,
        appointments=appointments,
        filtered=bool(scope.grant.team or aircraft),
        personnel=not scope.limited,
    )


def shared_decisions(model, scene, scope, elapsed, params):
    """Restrict before pagination. Never give a team audience fleet economics."""
    ensure(
        params.keys() <= {"panel", "q", "filter", "offset", "aircraft", "level", "unit"}
    )
    team = scope.grant.team
    if team:
        ensure(
            not ("level" in params or "unit" in params or "aircraft" in params)
            and params.get("panel", "interventions") == "interventions",
            403,
            "team_actions_only",
        )
        params = params | dict(level="team", unit=team, panel="interventions")
    if scope.limited:
        ensure("q" not in params, 403, "agent_search_restricted")
    view = decisions(model, scene, elapsed=elapsed, **params)
    if team:
        keys = {a.job for a in opening(model, scene).assignments if a.team == team}
        rows = view["page"]["items"]
        for item in rows:
            item["waiting_for"] = [k for k in item["waiting_for"] if k in keys]
            item["waiting_jobs"] = [k for k in item["waiting_jobs"] if k in keys]
            for key in ("delta", "scenario", "alternatives"):
                item.pop(key, None)
        return dict(
            team=team,
            asof=view["asof"],
            panel="interventions",
            page=view["page"],
            counts=view["selection"]["counts"],
        )
    if scope.limited:
        for item in view.get("priority", []):
            item.pop("bemsids", None)
        if view["panel"] == "interventions":
            for item in view["page"]["items"]:
                item.pop("bemsids", None)
    return view


def guide(model, scene, elapsed, params):
    """Bound a private guide read to the published revision and server clock."""
    ensure(
        set(params) == {"question"}
        and type(params["question"]) is str
        and 0 < len(params["question"]) <= 500
    )
    question = params["question"]
    ensure(
        decision_explain.INTENT.search(question)
        and not re.search(
            r"\b(?:minute|as of|at close|cutoff|scene|replay|plan|outlook)\b",
            question,
            re.I,
        ),
        400,
        "choose_current_decision_topic",
    )
    text, _, _, asof, extra = decision_explain.explain(
        model, scene, question + " at minute " + str(elapsed), ID.search(question)
    )
    return dict(answer=text, asof=asof, **extra)


def changes(db, scope, after):
    """Cursor is exclusive. Payloads are references, never raw reports."""
    params = [after]
    query = """SELECT o.cursor, o.topic,o.epoch,o.occurred,o.team,o.serial,p.plan
        FROM outbox o JOIN publications p ON p.epoch=o.epoch WHERE o.cursor>?"""
    if scope.grant.team:
        query += " AND (o.team IS NULL OR o.team=?)"
        params.append(scope.grant.team)
    query += " ORDER BY o.cursor LIMIT 51"
    rows = list(db.execute(query, params))
    page = rows[:50]
    return dict(
        items=[
            dict(
                id=r["cursor"],
                topic=r["topic"],
                epoch=r["epoch"],
                plan_id=r["plan"],
                recorded=stamp(r["occurred"]),
                team=r["team"],
                reason_version=r["serial"],
            )
            for r in page
        ],
        next_cursor=page[-1]["cursor"] if page else after,
        more=len(rows) > 50,
    )


def counter(params, name):
    ensure(params.keys() <= {name})
    v = params.get(name, 0)
    ensure(
        (type(v) is int and 0 <= v < 2**63)
        or (type(v) is str and v.isascii() and v.isdecimal() and len(v) <= 18)
    )
    return int(v)


class Service:
    def __init__(self, store, model, grants, clock):
        ensure(
            all(
                type(k) is str and SUBJECT.fullmatch(k) and type(v) is Grant
                for k, v in grants.items()
            ),
            403,
            "invalid_directory",
        )
        self.store = store
        self.model = model
        self.grants = MappingProxyType(dict(grants))
        self.clock = clock

    def record_rejection(
        self, user, status, *, channel="http", operation="transport", at=None
    ):
        grant = self.grants.get(user) if type(user) is str else None
        try:
            with self.store.session(write=True) as db:
                self.store.audit(
                    db,
                    self.clock() if at is None else at,
                    user if grant else "unbound",
                    grant.role if grant else "none",
                    channel,
                    operation,
                    status,
                    self.store.epoch(db),
                )
        except (OSError, sqlite3.Error, Error):
            raise Error(503, "audit_unavailable") from None

    def request(
        self, user, operation, params=None, *, channel="http", write_authorized=False
    ):
        """Caller supplies the transport-authenticated subject separately from the message."""
        at = self.clock()
        ensure(type(at) is int, 503, "unavailable_clock")
        params = {} if params is None else params
        actor = "unbound"
        role = "none"
        operation = (
            operation
            if type(operation) is str and operation in OPERATIONS
            else "unknown"
        )
        channel = channel if channel in CHANNELS else "unknown"
        try:
            ensure(type(user) is str and user, 401, "authentication_required")
            grant = self.grants.get(user)
            ensure(grant, 403, "not_granted")
            actor = user
            role = grant.role
            ensure(
                channel in CHANNELS and operation in OPERATIONS,
                404,
                "unknown_operation",
            )
            grant.authorize(operation, channel)
            ensure(isinstance(params, dict))
            scope = Scope(actor, grant, channel)
            write = operation == "submit"
            ensure(
                not write or (channel == "http" and write_authorized is True),
                403,
                "trusted_write_required",
            )
            with self.store.session(write=write) as db:
                row = self.store.current(db)
                doc = self.store.load(row)
                epoch = row["epoch"]
                status = current(self.model, row, doc, at)
                ensure(
                    status == "current" or operation in ("status", "changes", "audit"),
                    503,
                    "dispatch_" + status,
                )
                result = self._execute(
                    db, scope, row, doc, status, operation, params, at
                )
                if write:
                    ensure(self.clock() == at, 409, "observation_changed")
                    trace = self.store.audit(
                        db,
                        at,
                        actor,
                        role,
                        channel,
                        operation,
                        200,
                        epoch,
                        result["serial"],
                    )
            if not write:
                # A different publication or a shift boundary during a slow read
                # invalidates the whole response before its audit can commit.
                with self.store.session(write=True) as db:
                    ensure(self.store.epoch(db) == epoch, 409, "publication_changed")
                    ensure(
                        current(self.model, row, doc, self.clock()) == status,
                        409,
                        "publication_window_changed",
                    )
                    trace = self.store.audit(
                        db, at, actor, role, channel, operation, 200, epoch
                    )
            return dict(
                contract=CONTRACT,
                synthetic=True,
                request_id=trace,
                publication=epoch,
                status=status,
                plan_id=row["plan"],
                revision=doc["identity"]["revision"],
                forecast_revision=doc["identity"]["forecast_revision"],
                availability_revision=doc["identity"]["availability_revision"],
                shift_number=doc["identity"]["shift_number"],
                credit_date=doc["identity"]["credit_date"],
                scene=row["scene"],
                asof=stamp(at),
                cutoff=stamp(doc["cut"]),
                valid_until=stamp(doc["until"]),
                data=result,
            )
        except Error as err:
            fault = err
        except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
            fault = Error(400, "invalid_request_or_evidence")
        except (OSError, sqlite3.Error, RuntimeError):
            fault = Error(503, "service_unavailable")
        self.record_rejection(
            user, fault.status, channel=channel, operation=operation, at=at
        )
        raise fault from None

    def _execute(self, db, scope, row, doc, status, op, params, at):
        scene = row["scene"]
        elapsed = at - doc["cut"]
        if op in ("status", "results"):
            ensure(not params)
        if op == "status":
            item = dict(
                current=status == "current",
                synthetic_watermarks=True,
                valid_until=stamp(doc["until"]),
                revision=doc["identity"]["revision"],
            )
            if scope.grant.role in ("manager", "consumer"):
                item.update(
                    source=doc["source"],
                    rows=doc["rows"],
                    forecast_revision=doc["identity"]["forecast_revision"],
                    board_digest=doc["board_digest"],
                    study_revision=doc["study_revision"],
                )
                if status == "withdrawn":
                    item["previous"] = last_verified(db, self.model, row)
            return item
        if op == "changes":
            return changes(db, scope, counter(params, "after"))
        if op == "audit":
            after = counter(params, "after")
            rows = db.execute(
                "SELECT * FROM access_log WHERE n>? ORDER BY n LIMIT 50", (after,)
            )
            return dict(items=[dict(x) for x in rows])
        if op == "submit":
            ensure(self.clock() == at, 409, "observation_changed")
            return reviews.submit(
                db, self.model, row, scope.grant, scope.user, params, at
            )
        if op == "reasons":
            return reviews.list_cases(
                db, self.model, scope.grant, scene, at, counter(params, "offset")
            )
        if op == "results":
            return reviews.closed(db, self.model, scope.grant, scene, at)
        if op == "dispatch":
            ensure(params.keys() <= {"aircraft"})
            if "aircraft" in params:
                ensure(
                    type(params["aircraft"]) is str
                    and re.fullmatch("A[0-9]{2}", params["aircraft"])
                )
            return dispatch(self.model, scene, scope, params.get("aircraft"))
        if op == "decisions":
            view = shared_decisions(self.model, scene, scope, elapsed, params)
            if not scope.limited:
                reviews.linked(db, self.model, scope.grant, scene, at, view)
            return view
        if op == "guide":
            return guide(self.model, scene, elapsed, params)
        raise Error(404, "unknown_operation")
