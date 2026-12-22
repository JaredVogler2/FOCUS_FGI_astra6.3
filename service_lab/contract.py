"""Separate documentation-only OpenAPI contract for the trusted WSGI rehearsal.

The shipped role-picker web app does not mount any of these routes.
"""

from contracts import (
    array,
    boolean,
    count,
    credit,
    digest,
    identifier as name,
    instant,
    maybe,
    names,
    record,
    ref,
    score,
    text,
)
from decision_contract import contract as decisions
from decision_service import PANELS
from fleet_claims import ROUTES, RELEASE_CHECK
from fleet_source import SCENES
from interventions import ORDER

from .http import AGENT, GET, POST, DISCOVERY
from .manifest import CONTRACT


def strict(**fields):
    return record(**fields) | {"additionalProperties": False}


def optional(shape, **fields):
    return shape | {"properties": shape["properties"] | fields}


def enum(items):
    return {"enum": list(items)}


def exactly(item):
    return array(item) | {"minItems": 1, "maxItems": 1}


def media(shape):
    return {"content": {"application/json": {"schema": shape}}}


def command():
    note = name | {"maxLength": 240}
    number = count | {"minimum": 1}
    timing = {"observed_minute": count | {"maximum": 479}}
    release = {"release": enum(RELEASE_CHECK)}
    report = optional(
        strict(action={"const": "report"}, job=name, cause=enum(ROUTES), note=note),
        opening=enum(SCENES),
        reference=text | {"maxLength": 80},
        **release,
        **timing,
    )
    observation = optional(
        strict(action={"const": "observe"}, id=number, note=note), **release, **timing
    )
    confirm = optional(
        strict(action={"const": "confirm"}, id=number, note=note), **release
    )
    decision = strict(
        action=enum(["decline", "acknowledge", "approve", "deny", "reverse"]),
        id=number,
        note=note,
    )
    return strict(
        epoch=number,
        plan_id=digest,
        version=count,
        key={"type": "string", "pattern": "^[A-Za-z0-9_-]{8,100}$"},
        event={"oneOf": [report, observation, confirm, decision]},
    )


def data():
    pointer = record(
        publication=count,
        scene=name,
        plan_id=digest,
        board_digest=digest,
        historical_only={"const": True},
    )
    status = optional(
        record(
            current=boolean,
            synthetic_watermarks={"const": True},
            valid_until=instant,
            revision=digest,
        ),
        source={
            "type": "object",
            "additionalProperties": record(revision=digest, through=instant),
        },
        rows=count,
        forecast_revision=digest,
        board_digest=digest,
        study_revision=digest,
        previous=maybe(pointer),
    )
    assignment = optional(
        strict(
            job=name,
            soi=name,
            aircraft=name,
            team=name,
            start=instant,
            end=instant,
            minutes=count,
            protected=boolean,
            line_number=maybe(name),
            superintendent=maybe(name),
            mbu=maybe(name),
        ),
        crew=names,
        bemsids=names,
    )

    def people(visible):
        row = (
            record(crew=names | {"minItems": 1}, bemsids=names | {"minItems": 1})
            if visible
            else {"properties": {"crew": False, "bemsids": False}}
        )
        return record(assignments=array(row), appointments=array(row))

    dispatch = strict(
        artifact={"const": "verified-opening"},
        assignments=array(assignment),
        appointments=array(assignment),
        filtered=boolean,
        personnel=boolean,
    ) | {
        "if": record(personnel={"const": True}),
        "then": people(True),
        "else": people(False),
    }
    event = strict(
        id=count,
        topic=name,
        epoch=count,
        plan_id=digest,
        recorded=instant,
        team=maybe(name),
        reason_version=maybe(count),
    )
    changes = strict(
        items=array(event) | {"maxItems": 50}, next_cursor=count, more=boolean
    )
    history = strict(
        by=name,
        action=name,
        note=name,
        recorded=instant,
        observed_minute=maybe(count),
        release=maybe(name),
    )
    case = strict(
        id=count,
        opening=enum(SCENES),
        job=name,
        team=name,
        cause=enum(ROUTES),
        routed_to=names,
        state=name,
        reason=text,
        relieved=count,
        reference=text,
        pending=names,
        history=array(history),
    )
    reasons = strict(
        items=array(case) | {"maxItems": 50}, version=count, next_offset=maybe(count)
    )
    audit = strict(
        n=count,
        request_id=name,
        recorded_utc=instant,
        at=count,
        actor=name,
        role=name,
        channel=name,
        operation=name,
        status=count,
        epoch=count,
        serial=maybe(count),
    )
    result = maybe(
        strict(
            opening=enum(SCENES),
            score=score,
            planned=count,
            **{k: maybe(count) for k in "BEPXS"},
        )
    )
    decision = decisions(
        dict(
            synthetic={"const": True},
            scene=enum(SCENES),
            revision=digest,
            plan_id=digest,
            forecast_revision=digest,
            availability_revision=digest,
            cutoff=instant,
            scenario={"const": "synthetic-arrival-outlook"},
            **credit,
        ),
        personnel_optional=True,
    )
    summary = strict(id=count, cause=enum(ROUTES), routed_to=names, state=name)
    scoped_action = record(
        job=name,
        team=name,
        tier=enum(ORDER),
        action=name,
        owner=name,
        reports=array(summary),
    )
    team = strict(
        team=name,
        asof=instant,
        panel={"const": "interventions"},
        reason_version=count,
        page=record(
            count=count,
            offset=count,
            next_offset=maybe(count),
            items=array(scoped_action),
        ),
        counts=record(**{k: count for k in ORDER}),
    )
    return dict(
        status=status,
        dispatch=dispatch,
        changes=changes,
        decisions={"oneOf": [decision, team]},
        reasons=reasons,
        results=strict(original=result, adjusted=result),
        audit=strict(items=array(audit)),
        submit=strict(serial=count, version=count, replayed=boolean),
    )


def envelope(operation, shape):
    current = operation not in ("status", "changes", "audit")
    return strict(
        contract={"const": CONTRACT},
        synthetic={"const": True},
        request_id=name,
        publication=count,
        status=enum(
            ["current"] if current else ["current", "withdrawn", "expired", "future"]
        ),
        plan_id=digest,
        revision=digest,
        forecast_revision=digest,
        availability_revision=digest,
        scene=enum(SCENES),
        asof=instant,
        cutoff=instant,
        valid_until=instant,
        **credit,
        data=shape,
    )


def agent_shapes():
    part = record(content_type={"const": "text/plain"}, content=name)
    call = optional(
        strict(
            agent_name={"const": AGENT["name"]},
            input=exactly(
                optional(
                    strict(
                        parts=exactly(
                            optional(
                                strict(content=name | {"maxLength": 500}),
                                content_type={"const": "text/plain"},
                                content_encoding={"const": "plain"},
                                content_url={"type": "null"},
                                name={"type": "null"},
                                metadata={"type": "null"},
                            )
                        )
                    ),
                    role={"const": "user"},
                    created_at=maybe(instant),
                    completed_at=maybe(instant),
                )
            ),
        ),
        mode={"const": "sync"},
        session={"type": "null"},
        session_id={"type": "null"},
    )
    response = record(
        run_id={"type": "string", "format": "uuid"},
        agent_name={"const": AGENT["name"]},
        status={"const": "completed"},
        output=exactly(record(role=name, parts=exactly(part))),
    )
    agent = record(
        name={"const": AGENT["name"]},
        description=name,
        input_content_types=names,
        output_content_types=names,
    )
    return call, {
        "/ping": strict(),
        "/agents": record(agents=exactly(agent)),
        "/agents/fgi-guide": agent,
        "/runs": response,
    }


SUMMARIES = {
    "status": "Check validity, plan and complete-through revisions",
    "dispatch": "Read authorized commitments for the active shift",
    "decisions": "Read the current synthetic decision panel within the trusted scope",
    "changes": "Poll event references after an exclusive cursor",
    "audit": "Read restricted audit records after the last sequence",
    "reasons": "Read the authorized team or desk log",
    "results": "Compare prior closed original and reviewed scores",
    "submit": "Append one authorized team event with optimistic concurrency and retry protection",
    "/ping": "ACP service check",
    "/agents": "List the read-only ACP guide",
    "/agents/fgi-guide": "Read the synchronous agent manifest",
    "/runs": "Answer one plain-text question on current evidence",
}


def schema():
    shapes = {op: envelope(op, value) for op, value in data().items()}
    shapes["command"] = command()
    shapes["agentRequest"], agents = agent_shapes()
    shapes["error"] = strict(error=name)
    shapes["agentError"] = strict(code=name, message=name)
    aircraft = name | {"pattern": "^A[0-9]{2}$"}
    queries = {
        "changes": {"after": count},
        "audit": {"after": count},
        "reasons": {"offset": count},
        "dispatch": {"aircraft": aircraft},
        "decisions": dict(
            panel=enum(PANELS),
            aircraft=aircraft,
            level=enum(["fgi", "team", "superintendent", "mbu"]),
            unit=text,
            filter=text,
            q=text | {"maxLength": 80},
            offset=count,
        ),
    }
    paths = {}
    for method, routes in (("get", GET), ("post", POST)):
        for path, op in routes.items():
            agent = path in DISCOVERY or path == "/runs"
            label = path if agent else op
            out = agents[path] if agent else ref(op)
            responses = {
                "200": dict(description="Authorized synthetic response", **media(out)),
                "default": dict(
                    description="Access denied, conflict, invalid input or unavailable evidence",
                    **media(ref("agentError" if agent else "error")),
                ),
            }
            spec = dict(
                operationId="fgi_"
                + label.strip("/").replace("/", "_").replace("-", "_"),
                summary=SUMMARIES[label],
                responses=responses,
                parameters=[
                    {"name": k, "in": "query", "required": False, "schema": v}
                    for k, v in queries.get(label, {}).items()
                ],
            )
            if method == "post":
                spec["requestBody"] = dict(
                    required=True, **media(ref("agentRequest" if agent else "command"))
                )
            paths.setdefault(path, {})[method] = spec
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "FOCUS FGI · private synthetic rehearsal",
            "version": "1.0.0",
            "description": "Separate private WSGI adapter. No public endpoint. Use a trusted authenticated subject. "
            "Only the server may bind identity, grant, physical observation time or write authorization. "
            "The adapter has no login implementation. Fields and authority depend on the server grant.",
        },
        "paths": paths,
        "components": {"schemas": shapes},
        "x-fgi-authority": "Authenticated server middleware required for every route. Never trust browser-supplied identities.",
    }
