"""Versioned JSON response shapes and evidence keys for synthetic integration clients."""


def catalog(data):
    """No journal records in this source manifest. Its IDs are reproducible over MCP."""
    f = data["frozen"]
    return {
        "revision": data["revision"],
        "synthetic": True,
        "sources": data["sources"],
        "cutoff": data["cutoff"],
        "zone": data["zone"],
        "plan_id": f["id"],
        "credit_date": f["credit_date"],
        "shift_number": f["shift_number"],
        "revisions": {
            "opening": f["source"],
            "materials": f["material_revision"],
            "labor": f["labor_revision"],
        },
        "authority": {
            "assignments": "baseline",
            "confirmations": "closure",
            "provisional": "tracker",
            "material_history": "etracs",
            "posted_clocks": "labor",
            "conditional_forecast": "fleet",
            "sensitivity": "miss-impact",
            "feedback": "reviews",
            "self_reports": "handoffs",
            "performance": "rollup",
            "inspection_exercise": "inspections",
            "customer_inspection_outlook": "inspections/customer",
        },
        "identity": {
            "job": ["soi"],
            "inspection": ["aircraft", "line_number", "soi"],
            "material_impact": ["etrac_id", "part_number", "line_number", "soi"],
            "posted_clock": ["transaction_id", "bemsid", "soi"],
            "frozen_assignment": ["plan_id", "soi"],
            "shift": ["credit_date", "shift_number"],
        },
    }


def ref(name):
    return {"$ref": "#/components/schemas/" + name}


def record(**fields):
    return dict(type="object", required=list(fields), properties=fields)


def array(shape):
    return dict(type="array", items=shape)


def maybe(shape):
    return {"anyOf": [shape, {"type": "null"}]}


text = {"type": "string"}
number = {"type": "number"}
count = {"type": "integer", "minimum": 0}
boolean = {"type": "boolean"}
identifier = {"type": "string", "minLength": 1}
digest = {"type": "string", "pattern": "^[0-9a-f]{64}$"}
day = {"type": "string", "format": "date"}
instant = {
    "type": "string",
    "pattern": r"^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d)$",
    "description": "ISO 8601 physical timestamp including UTC offset, at least minute precision.",
}
credit = dict(credit_date=day, shift_number={"type": "integer", "enum": [1, 2, 3]})
staff = dict(team=identifier, superintendent=identifier, mbu=identifier)
identity = dict(revision=identifier, cutoff=instant)
units = maybe(number)
names = array(identifier)
person_minutes = count | {
    "description": "Frozen standard minutes multiplied by the size of the crew."
}
score = maybe({"type": "number", "minimum": 0, "maximum": 100})


def shapes():
    assignment = dict(
        soi=identifier,
        job=identifier,
        aircraft=identifier,
        crew=names,
        bemsids=names,
        line_number=maybe(identifier),
        start=instant,
        end=instant,
        protected=boolean,
        minutes=person_minutes,
    )
    job = dict(
        id=identifier,
        soi=identifier,
        line_number=identifier,
        title=identifier,
        aircraft=identifier,
        minutes=count
        | {
            "description": "Planned elapsed task minutes, before multiplying by crew size."
        },
        status={"enum": ["This shift", "Forecast", "Blocked"]},
        start=maybe(instant),
        end=maybe(instant),
        crew=names,
        bemsids=names,
        protected=boolean,
        reason=maybe(text),
        parents=names,
        downstream=names,
        rank=count,
        rate=units,
        **staff,
    )
    closed = dict(
        plan_id=digest,
        start=instant,
        end=instant,
        planned=count,
        earned=count,
        still_open=count,
        unresolved=count,
        planned_minutes=person_minutes,
        earned_minutes=person_minutes,
        score=score,
        outcomes=array(ref("Outcome")),
    )
    outlook = dict(
        id=identifier, goal=day, finish=maybe(instant), open=count, blocked=count
    )
    totals = dict(
        score=score,
        B=units,
        E=units,
        P=units,
        X=units,
        S=units,
        planned=units,
        earned=units,
        unresolved=units,
    )
    summary = totals | dict(gap=units, count=count)
    provisional = dict(
        planned=count,
        due=count,
        confirmed=count,
        confirmed_due=count,
        late=count,
        blocked=count,
        due_minutes=count,
        earned_minutes=count,
        gap_minutes=count,
        on_time=count,
    )
    impact = dict(
        soi=identifier,
        aircraft=identifier,
        protected=names,
        deferred=names,
        verified=boolean,
        outcome=identifier,
        unaffected=count,
        fleet_delta=units,
        target_delta=units,
        delay_minutes=units,
        release=maybe(instant),
        largest_increase=maybe(ref("Effect")),
    )
    report = dict(
        id=count,
        revision=identifier,
        job=identifier,
        actor=identifier,
        state=identifier,
        created=instant,
    )
    source = dict(plan_id=digest, revision=identifier, cutoff=instant, **credit)
    activity = dict(
        issued=count,
        open=count,
        resolved=count,
        cancelled=count,
        estimated=count,
        released=count,
        excess=count,
        actual_minutes=count,
        estimated_minutes=count,
    )
    phase = {
        "enum": [
            "Awaiting start",
            "Write-up open",
            "Address findings",
            "Ready to revalidate",
            "Ready to close",
            "Closed",
        ]
    }
    times = dict(
        forecast_opening=maybe(instant),
        forecast_recheck=maybe(instant),
        forecast_close=maybe(instant),
    )
    return {
        "InspectionCounts": record(**activity),
        "InspectionBalance": record(
            **activity,
            phase=phase,
            started=maybe(instant),
            writeup=maybe(instant),
            validated=maybe(instant),
            closed=maybe(instant),
            failures=count,
            can_validate=boolean,
        ),
        "InspectionTag": record(
            soi=identifier,
            issued=instant,
            ended=maybe(instant),
            state={"enum": ["open", "cancelled", "resolved"]},
            team=identifier,
            workers={"type": "integer", "minimum": 1},
            minutes=person_minutes,
            committed=boolean,
            known_at_cutoff=boolean,
            blocked_at_cutoff=maybe(text),
            forecast_start=maybe(instant),
        ),
        "Inspection": record(
            aircraft=identifier,
            line_number=identifier,
            soi=identifier,
            expected=count,
            minutes_per_estimate=person_minutes,
            **times,
            opening=ref("InspectionBalance"),
            current=ref("InspectionBalance"),
            tags=array(ref("InspectionTag")),
        ),
        "InspectionAppointment": record(
            **assignment,
            **staff,
            phase={"enum": ["opening", "revalidation"]},
            observed=maybe(instant),
        ),
        "InspectionOutlook": record(
            aircraft=identifier,
            inspection=count,
            phase=phase,
            open=count,
            **times,
            validated=maybe(instant),
            closed=maybe(instant),
        )
        | {"additionalProperties": False},
        "SourceManifest": record(
            **source,
            synthetic={"const": True},
            zone=identifier,
            sources={"type": "object"},
            revisions=record(opening=digest, materials=digest, labor=digest),
            authority={"type": "object"},
            identity={"type": "object", "additionalProperties": names},
        ),
        "Calendar": record(
            **credit,
            zone=identifier,
            physical_at=instant,
            start=instant,
            end=instant,
            elapsed_minutes=count,
        ),
        "Snapshot": record(
            **identity,
            synthetic={"const": True},
            jobs=array(ref("Job")),
            frozen=ref("Baseline"),
            penalty=units,
            fleet=array(ref("Forecast")),
            mechanics=array(ref("Mechanic")),
        ),
        "Job": record(**job),
        "DispatchJob": record(
            **(
                job
                | dict(
                    status={"const": "This shift"},
                    crew=names | {"minItems": 1},
                    bemsids=names | {"minItems": 1},
                    start=instant,
                    end=instant,
                )
            )
        ),
        "Baseline": record(
            id=digest,
            source=digest,
            labor_revision=digest,
            material_revision=digest,
            start=instant,
            end=instant,
            assignments=array(ref("Assignment")),
            **credit,
        ),
        "Assignment": record(**assignment, **staff),
        "Observation": record(
            **assignment,
            **staff,
            state={
                "enum": ["Confirmed", "Blocked", "Overdue", "In window", "Upcoming"]
            },
            due=boolean,
            reported=maybe(text),
            finished=maybe(instant),
            observed=maybe(instant),
            reason=maybe(text),
            etracs=names,
            waiting_for=names,
        ),
        "Tracker": record(
            **credit,
            plan_id=digest,
            revision=identifier,
            provisional={"const": True},
            asof=instant,
            rows=array(ref("Observation")),
            teams=array(record(**provisional, team=identifier)),
            summary=record(**provisional),
            materials=array(ref("Impact")),
        ),
        "Outcome": record(
            **assignment,
            state={"enum": ["Completed", "Still open", "Unresolved"]},
            finished=maybe(instant),
            observed=maybe(instant),
        ),
        "Closure": record(
            **closed, **credit, new_open=maybe(names), unplanned=maybe(names)
        ),
        "ReferenceClosure": record(
            **closed,
            board=digest,
            next_plan_id=digest,
            previous_scene=identifier,
            scene=identifier,
        ),
        "Impact": record(
            etrac_id=identifier,
            part_number=identifier,
            line_number=identifier,
            soi=identifier,
            ecd=maybe({"anyOf": [day, instant]}),
            need=maybe(instant),
            active=boolean,
            recorded_at=instant,
            effective_at=instant,
            status={"enum": ["open", "received", "removed", "reopened"]},
        ),
        "PostedClock": record(
            bemsid=identifier,
            soi=identifier,
            transaction_id=identifier,
            start=instant,
            end=instant,
            recorded=instant,
            minutes={"type": "integer", "minimum": 1},
        ),
        "Mechanic": record(
            **staff,
            name=identifier,
            bemsid=identifier,
            on_shift=boolean,
            shift_numbers=array(credit["shift_number"]),
            assignments=names,
            history=array(
                record(
                    soi=identifier,
                    bemsid=identifier,
                    touches=count,
                    minutes=count,
                    last_clock=instant,
                )
            ),
        ),
        "Period": record(
            **identity,
            period={"enum": ["shift", "day", "range"]},
            coverage=record(expected=count, closed=count, complete=boolean),
            summary=record(**summary),
            groups=array(record(**summary, name=identifier)),
            trend=array(
                record(
                    **summary, **credit, plan_id=digest, at=instant, selected=boolean
                )
            ),
        ),
        "Performance": record(
            revision=identifier,
            last_close=ref("Closure"),
            history=array(record(**totals, **staff, at=instant)),
        ),
        "Effect": record(
            aircraft=identifier,
            release=maybe(instant),
            simulated=maybe(instant),
            delay_minutes=units,
            delta=units,
        ),
        "Miss": record(**impact)
        | {
            "if": {"properties": {"verified": {"const": True}}},
            "then": record(
                effects=array(ref("Effect")),
                priced=count,
                fleet_size=count,
                lost=names,
                gained=names,
                simulated=maybe(instant),
            ),
            "else": {
                "properties": {
                    "fleet_delta": {"type": "null"},
                    "target_delta": {"type": "null"},
                }
            },
        },
        "Outlook": record(**outlook) | {"additionalProperties": False},
        "Forecast": record(**outlook, rate=units, cost=units, shift=count),
        "ReviewEvent": record(
            **report,
            **credit,
            plan_id=digest,
            ticket=count,
            kind=identifier,
            note=identifier,
        ),
        "Review": record(
            id=count,
            job=identifier,
            version=count,
            kind=identifier,
            state=identifier,
            owner=identifier,
            origin=record(**source),
            carried=boolean,
            evidence=record(soi=identifier, parents=names, minutes=count),
            history=array(ref("ReviewEvent")),
        ),
        "Handoff": record(**report, elapsed=count),
        "Error": record(error=identifier),
    }


def envelopes():
    def listing(kind, **more):
        return record(**identity, items=array(ref(kind)), **more)

    return {
        "reference": record(
            scenes=names,
            attached=boolean,
            timing={"type": "object"},
            pull_timing=record(full=number, delta=number, reuse=number),
            readiness=record(
                limit_s={"const": 900},
                ordinary_paths=count,
                fallbacks=count,
                measured_display=boolean,
                passed=maybe(count),
                slowest_display_s=maybe(number),
                slowest_scene=maybe(identifier),
                slowest_mode=maybe(identifier),
                slowest_forecast_s=number,
            ),
            receipt=record(
                scene=identifier,
                mode=identifier,
                verified={"const": True},
                open=count,
                planned=count,
                covered=count,
                eligible=count,
                next_shift=count,
                board=digest,
                forecast=digest,
                penalty=units,
                known_subtotal=number,
                board_s=number,
                forecast_s=number,
            ),
        ),
        "reference/closure": ref("ReferenceClosure"),
        "inspections": listing(
            "Inspection",
            **credit,
            opening_revision=digest,
            plan_id=digest,
            synthetic={"const": True},
            scenario={"const": "inspections"},
            shift=identifier,
            asof=instant,
            provisional=boolean,
            opening=ref("InspectionCounts"),
            current=ref("InspectionCounts"),
            assignments=array(ref("Observation")),
            appointments=array(ref("InspectionAppointment")),
            materials=array(ref("Impact")),
            previous=maybe(ref("Closure")),
            forecast=record(
                release=maybe(instant),
                without_estimates=maybe(instant),
                delta_minutes=units,
                fleet_penalty=units,
                without_estimates_penalty=units,
                delta_units=units,
                verified={"const": True},
            ),
        ),
        "inspections/customer": listing(
            "InspectionOutlook", **credit, synthetic={"const": True}
        )
        | {"additionalProperties": False},
        "sources": ref("SourceManifest"),
        "snapshot": ref("Snapshot"),
        "baseline": ref("Baseline"),
        "calendar": ref("Calendar"),
        "closure": ref("Closure"),
        "tracker": ref("Tracker"),
        "jobs": listing("Job", plan_id=digest, **credit),
        "jobs/{id}": record(
            revision=identifier,
            operation=ref("Job"),
            causes=array(record(path=names, reason=identifier)),
            aircraft=ref("Forecast"),
        ),
        "dispatch": listing("DispatchJob", plan_id=digest, **credit),
        "fleet": listing("Forecast", plan_id=digest, **credit),
        "customer": record(
            **identity, synthetic={"const": True}, fleet=array(ref("Outlook"))
        )
        | {"additionalProperties": False},
        "shortages": listing("Impact", plan_id=digest, **credit),
        "etracs": listing("Impact", plan_id=digest, asof=instant, provisional=boolean),
        "mechanics": listing("Mechanic", labor_revision=digest),
        "labor": listing("PostedClock", labor_revision=digest, touches=count),
        "priorities": listing(
            "Job", plan_id=digest, provisional=boolean, asof=instant, **credit
        ),
        "miss-impact": listing("Miss", plan_id=digest, assumption=identifier, **credit),
        "performance": ref("Performance"),
        "rollup": ref("Period"),
        "reviews": array(ref("Review")),
        "events": array(ref("ReviewEvent")),
        "handoffs": array(ref("Handoff")),
    }


def describe(paths):
    """Attach typed success and error responses to the documented REST surface."""
    gets = envelopes()
    posts = {
        "ask": record(
            answer=identifier,
            context=text,
            source=identifier,
            revision=identifier,
            asof=instant,
            links=names,
        ),
        "reviews": record(ticket=count, version=count, state=identifier),
        "handoffs": record(version=count, state=identifier),
    }
    for path, item in paths.items():
        key = path.removeprefix("/api/v1/")
        for method, formats in (("get", gets), ("post", posts)):
            if method not in item:
                continue
            operation = item[method]
            operation["operationId"] = (
                method
                + "_"
                + key.replace("/", "_").replace("-", "_").replace("{id}", "by_id")
            )
            responses = operation["responses"]
            if key != "reference/board":
                responses["200"]["content"] = {
                    "application/json": {"schema": formats[key]}
                }
            for code, message in (
                (400, "Invalid request"),
                (409, "Stale revision or evidence conflict"),
                (503, "Source unavailable"),
            ):
                responses[str(code)] = dict(
                    description=message,
                    content={"application/json": {"schema": ref("Error")}},
                )
