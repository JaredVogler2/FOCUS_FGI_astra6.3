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
            "independent_fleet_replay": "economics",
            "fleet_commitments": "economics/dispatch",
            "fleet_projection": "economics/forecast",
            "fleet_dependency_evidence": "economics/job",
            "fleet_shift_review": "economics/tracker",
            "fleet_training_needs": "economics/training",
            "fleet_checks": "economics/inspections",
            "fleet_customer_visits": "economics/visits",
            "fleet_shift_performance": "economics/performance",
            "fleet_method_evidence": "economics/study",
            "arrival_based_plan": "outlook",
            "part_planning_dates": "outlook/parts",
            "firm_assignments": "outlook/dispatch",
            "through_completion": "outlook/forecast",
            "outlook_dependencies": "outlook/job",
            "outlook_provisional": "outlook/tracker",
            "outlook_training_needs": "outlook/training",
            "outlook_checks": "outlook/inspections",
            "outlook_customer_visits": "outlook/visits",
            "planning_runtime": "outlook/runtime",
            "forecast_method_evidence": "outlook/study",
            "outlook_closed_results": "outlook/performance",
            "outlook_shift_decisions": "outlook/decisions",
        },
        "identity": {
            "job": ["soi"],
            "inspection": ["aircraft", "line_number", "soi"],
            "material_impact": ["etrac_id", "part_number", "line_number", "soi"],
            "posted_clock": ["transaction_id", "bemsid", "soi"],
            "frozen_assignment": ["plan_id", "soi"],
            "shift": ["credit_date", "shift_number"],
            "economic_job": ["scene", "plan_id", "job"],
            "part_projection": [
                "plan_id",
                "availability_revision",
                "impact",
                "part",
                "line",
                "soi",
            ],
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
            recipients=names,
            origin=record(**source),
            carried=boolean,
            evidence=record(soi=identifier, parents=names, minutes=count),
            history=array(ref("ReviewEvent")),
        ),
        "Handoff": record(**report, elapsed=count),
        "Error": record(error=identifier),
    }


# Keep the schema independent of the scheduler. An exact method census avoids
# accepting a duplicate in place of a slower or more expensive comparator.
FLEET_METHODS = ["baseline", "delay", "search", "capacity", "closeout", "restart"]


def method_array(item):
    return array(item) | {
        "minItems": len(FLEET_METHODS),
        "maxItems": len(FLEET_METHODS),
        "allOf": [
            {
                "contains": record(method={"const": m}),
                "minContains": 1,
                "maxContains": 1,
            }
            for m in FLEET_METHODS
        ],
    }


def visit_schema(public):
    fields = dict(
        status={"enum": ["recorded", "firm", "forecast", "unscheduled"]},
        at=maybe(instant),
        end=maybe(instant),
    )
    if not public:
        fields["crew"] = names

    def state(kind, at, end):
        constraints = dict(status={"const": kind}, at=at, end=end)
        if not public:
            constraints["crew"] = {"minItems": 1} if kind == "firm" else {"maxItems": 0}
        return {"properties": constraints}

    absent = {"type": "null"}
    return record(**fields) | {
        "additionalProperties": False,
        "oneOf": [
            state("firm", instant, instant),
            state("forecast", instant, instant),
            state("recorded", instant, absent),
            state("unscheduled", absent, absent),
        ],
    }


def visits_contract(keys):
    visit = visit_schema(True)
    display = record(
        aircraft=identifier,
        number={"type": "integer", "minimum": 1, "maximum": 9},
        opening=visit,
        revalidation=visit,
    ) | {"additionalProperties": False}
    return record(
        synthetic={"const": True},
        timeline={"const": "economics"},
        scene=keys["scene"],
        cutoff=instant,
        visits=array(display),
    ) | {"additionalProperties": False}


def inspection_contract(keys):
    visit = visit_schema(False)
    tag = record(
        job=identifier,
        state=identifier,
        issued=instant,
        resolved=maybe(instant),
        scheduled=maybe(instant),
        committed=boolean,
    )
    row = record(
        key=identifier,
        soi=identifier,
        line=identifier,
        aircraft=identifier,
        team=identifier,
        inspection_team=identifier,
        phase=identifier,
        expected=count,
        remaining=count,
        reserve_minutes=count,
        outstanding=count,
        open_minutes=count,
        findings=array(tag),
        writeup=maybe(instant),
        can_validate=boolean,
        opening=visit,
        revalidation=visit,
        baseline_finish=maybe(instant),
        closed=maybe(instant),
    )
    return record(**keys, level=identifier, unit=text, checks=array(row))


def training_contract(keys):
    positive = {"type": "integer", "minimum": 1}
    example = record(
        job=identifier,
        soi=identifier,
        aircraft=identifier,
        line_number=maybe(identifier),
        start=instant,
        position=count,
        committed=boolean,
        conditional=boolean,
        protected=boolean,
        backup=boolean,
        critical=maybe(boolean),
        tight_links=names,
        slip_cost=maybe(count),
    )
    option = record(
        bemsid=identifier,
        learn=names | {"minItems": 1},
        matches=positive,
        options=count,
        coverage=array(
            record(job=identifier, position=count, exchange=maybe(identifier))
        ),
        slack_unknown=count,
        direct=count,
        uncovered=count,
        critical=count,
        tight=count,
        slip_cost=maybe(count),
        example=example,
        method={"enum": ["capacity", "direct", "exchange"]},
        exchange=maybe(identifier),
        priority=maybe(positive),
        additional=count,
    )
    option.update(
        {
            "if": record(method={"const": "exchange"}),
            "then": record(exchange=identifier),
            "else": record(exchange={"type": "null"}),
        }
    )
    metrics = dict(
        seats=count,
        fixed=count,
        thin=count,
        no_backup=count,
        critical=count,
        tight=count,
        slack_unknown=count,
        potential=count,
        new_coverage=count,
        committed=count,
        conditional=count,
    )
    package = record(
        **staff,
        shift_number=credit["shift_number"],
        role=identifier,
        requirements=array(names),
        rank=positive,
        band={"enum": ["single", "gap", "flex", "capacity", "review", "covered"]},
        shortlist=count,
        **metrics,
        minimum_qualified=positive,
        candidates=count,
        flexible=count,
        slip_cost=maybe(count),
        target_cost=maybe(count),
        examples=array(example),
        jobs=names,
        people=array(option),
    )
    return record(
        **keys,
        window={"enum": ["shift", "day", "week"]},
        shifts={"enum": [1, 3, 21]},
        end=instant,
        level=identifier,
        unit=text,
        units=record(team=names, superintendent=names, mbu=names),
        threshold=positive,
        complete_cost=boolean,
        undated=count,
        unmapped=count,
        summary=record(**metrics, people=count, support=count),
        packages=array(package),
    )


def fleet_contracts():
    """Independent Eastern replay. Keep its identity distinct from the UTC demo."""
    keys = dict(
        **credit,
        revision=digest,
        cutoff=instant,
        synthetic={"const": True},
        plan_id=digest,
        forecast_revision=digest,
        method={"enum": list(FLEET_METHODS)},
        scene={
            "enum": [
                "initial",
                "quiet",
                "busy",
                "late",
                "removal",
                "fallback",
                "recovery",
            ]
        },
    )
    names_on_duty = names | {"minItems": 1}
    key = dict(
        job=identifier,
        soi=identifier,
        aircraft=identifier,
        line_number=maybe(identifier),
    )
    assignment = dict(
        **key,
        crew=names_on_duty,
        bemsids=names_on_duty,
        team=identifier,
        mbu=maybe(identifier),
        superintendent=maybe(identifier),
        start=instant,
        end=instant,
        minutes=person_minutes,
        protected=boolean,
    )
    preference = record(
        protected=boolean,
        slack_minutes=maybe(count),
        training_minutes=count,
        verified_alternative=maybe(instant),
        seats=array(
            record(
                bemsid=identifier,
                role=identifier,
                mode={"enum": ["critical", "development", "unknown"]},
                reason=identifier,
                satisfied=maybe(boolean),
                changed=boolean,
            )
        )
        | {"minItems": 1},
    )
    row = record(
        **key,
        preference=maybe(preference),
        start=maybe(instant),
        crew=names,
        bemsids=names,
        status={"enum": ["Blocked", "Committed", "Forecast"]},
        reason=maybe(identifier),
    ) | {
        "if": {"properties": {"status": {"const": "Blocked"}}},
        "then": record(
            start={"type": "null"}, reason=identifier, crew=names | {"maxItems": 0}
        ),
        "else": record(start=instant, reason={"type": "null"}, crew=names_on_duty),
        "allOf": [
            {
                "if": {"properties": {"status": {"const": "Committed"}}},
                "then": record(preference=preference, bemsids=names_on_duty),
                "else": record(
                    preference={"type": "null"}, bemsids=names | {"maxItems": 0}
                ),
            }
        ],
    }
    row["properties"]["material"] = ref("Impact")
    tiers = array(array(count) | {"minItems": 2, "maxItems": 2}) | {"minItems": 1}
    plane = record(
        aircraft=identifier,
        status={"enum": ["in_scope", "no_open_work", "unknown_date", "pre_gate"]},
        original=day,
        scheduled=maybe(day),
        before=maybe(count),
        alternatives=record(
            **{
                k: record(penalty=maybe(count), finish=maybe(instant))
                for k in FLEET_METHODS
            }
        ),
        penalty=maybe(count),
        finish=maybe(instant),
        delay_480=maybe(count)
        | {
            "description": "Additional units if this finish alone slips eight hours. Null without an approved clock and finish. A sensitivity only."
        },
        prior_finish=maybe(instant),
        minutes_changed=units,
        change=units,
        milestone={"enum": ["release", "handoff"]},
        lag=count,
        clock=identifier,
        day_offset={"type": "integer"},
        clock_minute=count,
        curve=tiers,
    ) | {
        "if": {"properties": {"penalty": {"type": "null"}}},
        "then": record(delay_480={"type": "null"}, change={"type": "null"}),
        "else": record(finish=instant, delay_480=count, change=number),
    }
    targets = record(opportunities=count, satisfied=count, before=count, changed=count)
    counts = {"type": "object", "additionalProperties": count}
    crew_report = record(
        seats=count, critical=targets, development=targets, skipped=counts, unmet=counts
    )
    org_model = {"const": "synthetic-team-rotation-v1"}
    reporting = record(
        organization_model=org_model,
        units=record(team=names, superintendent=names, mbu=names),
        paths=array(record(team=identifier, superintendent=identifier, mbu=identifier)),
    )
    reporting_scope = maybe(
        record(
            organization_model=org_model,
            level={"enum": ["fgi", "mbu", "superintendent", "team"]},
            unit=text,
            open=count,
            baseline=count,
            rework=count,
            next_shift=count,
            protected=count,
            appointments=count,
            blocked=counts,
            aircraft=counts,
            conditional_sois=count,
            conditional_by_aircraft=counts,
            parts=counts,
            holds=counts,
            crew=crew_report,
        )
    ) | {
        "description": "Whole selected organization at the cutoff before search and pagination. Null if no level was supplied. Parts count linked SOIs, including paths through other teams. These counts can overlap."
    }
    churn = record(kept=count, added=count, removed=count, changed=count)
    earlier = record(
        plan_id=digest,
        planned=count,
        earned=count,
        still_open=count,
        unresolved=count,
        score=score,
    )
    peer = record(
        method=keys["method"],
        selected=identifier,
        penalty=maybe(count),
        subtotal=count,
        priced=count,
        board_s=number,
        forecast_s=number,
    )
    point = dict(
        job=identifier,
        aircraft=maybe(identifier),
        soi=maybe(identifier),
        line_number=maybe(identifier),
        phase=maybe(identifier),
        state={
            "enum": [
                "Missing fact",
                "Committed",
                "Forecast",
                "Inspection duty",
                "Confirmed completion",
                "Blocked",
                "Outside dispatch",
            ]
        },
        start=maybe(instant),
        end=maybe(instant),
    )
    linked = record(
        **point,
        relation={"enum": ["FS", "FF", "SS", "SF", "SAME", "OVERLAP", "AFTER"]},
        lag_minutes={"type": "integer"},
        traversable=boolean,
    )
    monitored = record(
        **key,
        team=identifier,
        start=instant,
        end=instant,
        bemsids=names_on_duty,
        protected=boolean,
        minutes=person_minutes,
        state={
            "enum": [
                "Upcoming",
                "Due unconfirmed",
                "In window",
                "Blocked",
                "Check predecessor",
                "Confirmed",
                "Completed",
                "Still open",
                "Unresolved",
            ]
        },
        reason=maybe(identifier),
        waiting_for=names,
        etracs=names,
        finished=maybe(instant),
        observed=maybe(instant),
        due=boolean,
        slack_minutes=maybe(count),
        training_minutes=count,
        delay_480=maybe(count)
        | {
            "description": "Extra charge if this aircraft's milestone alone slips eight hours from the frozen forecast. Shared by its SOIs. Never sum across jobs."
        },
        review_order=maybe({"type": "integer", "minimum": 1})
        | {
            "description": "Intervention order within the selected reporting group. Null outside the review queue. Does not resequence work."
        },
    )
    paired = record(
        cases=count,
        wins=count,
        ties=count,
        losses=count,
        worst_delta=units,
        worst_regression=count,
        mean_delta=units,
    )
    choices = record(opportunities=count, before=count, satisfied=count, changed=count)
    study_method = record(
        method=keys["method"],
        name=identifier,
        approach=identifier,
        mean=number,
        full=paired,
        partial=paired,
        verified=count,
        limited=count,
        ordinary=count,
        passed=count,
        board_median=number,
        board_max=number,
        forecast_max=number,
        fallback_max=number,
        initial_max=number,
        recovery_max=number,
        churn=record(kept=count, changed=count, removed=count, added=count),
        critical=choices,
        development=choices,
    )
    basis_points = {**count, "maximum": 10_000}
    study_pair = record(
        quality=record(
            full=boolean,
            lower=count,
            remaining=count,
            upper_bp=maybe(count),
            baseline_total=maybe(count),
            reduction=maybe(count),
            captured_bp=maybe(basis_points),
        ),
        suite=identifier,
        scene=keys["scene"],
        cutoff=instant,
        eligible=count,
        finished=count,
        priced=count,
        unknown_finish=names,
        unknown_price=names,
        lower=count,
        higher=count,
        decreases=number,
        increases=count,
        contributors=record(
            largest={
                **array(
                    record(
                        aircraft=identifier,
                        minutes=number,
                        before=count,
                        after=count,
                        change=number,
                    )
                ),
                "maxItems": 2,
            },
            other_priced=count,
            other_change=number,
        ),
        reference=units,
        selected=units,
        total_change=units,
        reference_subtotal=count,
        selected_subtotal=count,
        partial_change=units,
        blocked=count,
        protected=count,
        ordinary=boolean,
        fallback=boolean,
        board_s=number,
        forecast_s=number,
        plan_id=digest,
        revision=digest,
    )
    study_pair["oneOf"] = [
        {
            "properties": {
                "quality": {
                    "properties": {
                        "full": {"const": True},
                        "baseline_total": count,
                        "reduction": count,
                    }
                },
                "selected": count,
                "reference": count,
                "total_change": number,
                "partial_change": {"type": "null"},
            }
        },
        {
            "properties": {
                "quality": {
                    "properties": {
                        "full": {"const": False},
                        "baseline_total": {"type": "null"},
                        "reduction": {"type": "null"},
                        "captured_bp": {"type": "null"},
                    }
                },
                "selected": {"type": "null"},
                "reference": {"type": "null"},
                "total_change": {"type": "null"},
                "partial_change": number,
            }
        },
    ]
    return {
        "economics/study": record(
            timeline={"const": "control"},
            synthetic={"const": True},
            method=keys["method"],
            label=identifier,
            selection_reason=identifier,
            revision=digest,
            implementation=digest,
            commit={"type": "string", "pattern": "^[0-9a-f]{40}$"},
            limit={"const": 900},
            options=array(record(key=identifier, title=identifier, unseen=boolean)),
            against=keys["method"],
            cohort=identifier,
            bounds=record(
                full=count,
                partial=count,
                ratios=count,
                max_remaining=maybe(count),
                worst_bp=maybe(count),
                minimum_captured_bp=maybe(basis_points),
                revision=digest,
            ),
            cases=array(study_pair),
            methods=method_array(study_method),
            refresh_suite=identifier,
            refresh_choice=identifier,
            refresh=array(
                record(
                    mode=identifier,
                    ordinary=count,
                    fallbacks=count,
                    pull_median=number,
                    board_median=number,
                    board_max=number,
                    forecast_max=number,
                    failure_board=number,
                )
            ),
        ),
        "economics/job": record(
            **keys,
            node=record(**point),
            minutes=count,
            team=maybe(identifier),
            tool=maybe(identifier),
            roles=names,
            requirements=maybe(array(names)),
            holds=names,
            parts=array(record(part=identifier, received=boolean)),
            reason=maybe(identifier),
            predecessors=array(linked),
            successors=array(linked),
        ),
        "economics/runtime": record(
            **keys,
            commit={"type": "string", "pattern": "^[0-9a-f]{40}$"},
            implementation=digest,
            display={"const": "complete-chromium-1440-390"},
            origin={"const": "earlier_of_first_pull_or_cutoff"},
            size=count,
            limit_s={"const": 900},
            verify_reserve_s=count,
            publication_reserve_s=count,
            ordinary_count=count,
            passed_count=count,
            fallback_count=count,
            median_board_s=maybe(number),
            worst_board_s=maybe(number),
            worst_scene=maybe(keys["scene"]),
            runs=array(
                record(
                    **credit,
                    scene=keys["scene"],
                    cutoff=instant,
                    plan_id=digest,
                    forecast_revision=digest,
                    revision=digest,
                    ordinary=boolean,
                    fallback=boolean,
                    mode=identifier,
                    passed=maybe(boolean),
                    pre_pull_s=number,
                    board_s=number,
                    forecast_s=number,
                    first_incumbent_s=number,
                    display_rows=count,
                    open=count,
                    fetched=count,
                    reused=count,
                    phases=array(
                        record(
                            key=identifier,
                            name=identifier,
                            seconds=number | {"minimum": 0},
                            elapsed=number | {"minimum": 0},
                        )
                    )
                    | {"minItems": 8, "maxItems": 8},
                )
                | {
                    "if": record(ordinary={"const": True}),
                    "then": record(passed=boolean),
                    "else": record(passed={"type": "null"}),
                }
            )
            | {"minItems": 1, "maxItems": 7},
        ),
        "economics/training": training_contract(keys),
        "economics/inspections": inspection_contract(keys),
        "economics/visits": visits_contract(keys),
        "economics/performance": record(
            **keys,
            organization_model={"const": "synthetic-team-rotation-v1"},
            units=record(team=names, superintendent=names, mbu=names),
            closed_through=maybe(identifier),
            results=maybe(
                {
                    "allOf": [
                        ref("Period"),
                        record(
                            score=score,
                            first=day,
                            last=day,
                            level=identifier,
                            unit=text,
                            group=identifier,
                            duty=identifier,
                            trend=array(
                                record(
                                    scene=identifier,
                                    cutoff=instant,
                                    closed_at=instant,
                                    closing_source=digest,
                                )
                            ),
                        ),
                        {
                            "if": record(coverage=record(complete={"const": False})),
                            "then": record(score={"type": "null"}),
                        },
                    ]
                }
            ),
        ),
        "economics/tracker": record(
            **keys,
            closed=boolean,
            has_following=boolean,
            asof=instant,
            elapsed=count | {"maximum": 480},
            team=maybe(identifier),
            teams=names,
            level={"enum": ["team", "superintendent", "mbu", "fgi"]},
            unit=text,
            organization_model={"const": "synthetic-team-rotation-v1"},
            units=record(team=names, superintendent=names, mbu=names),
            to_review=count,
            score=score,
            planned=count,
            planned_minutes=count,
            due=count,
            due_unconfirmed=count,
            confirmed=count,
            earned_minutes=count,
            states=counts,
            items=array(monitored),
        )
        | {
            "if": {"properties": {"closed": {"const": True}}},
            "then": record(elapsed={"const": 480}, has_following={"const": True}),
            "else": record(score={"type": "null"}, elapsed=count | {"maximum": 479}),
        },
        "economics": record(
            **keys,
            label=identifier,
            suite={"const": "heldout"},
            ordinary=boolean,
            eligible=count,
            finished=count,
            priced=count,
            open=count,
            blocked=counts,
            baseline=count,
            rework=count,
            conditional=count,
            penalty=maybe(count),
            subtotal=count,
            bound=maybe(count),
            covered_bound=count,
            part=maybe(identifier),
            part_state=maybe(identifier),
            impact=maybe(
                {
                    "allOf": [
                        ref("Impact"),
                        record(
                            aircraft=identifier,
                            ecd_state=identifier,
                            name=identifier,
                            history=array(
                                record(
                                    effective_at=instant,
                                    recorded_at=instant,
                                    status=identifier,
                                    ecd=maybe({"anyOf": [day, instant]}),
                                )
                            ),
                        ),
                    ]
                }
            ),
            inspectors=count,
            specialists=count,
            change=units,
            known_change=units,
            training_minutes=count,
            crew=crew_report,
            reporting=reporting,
            churn=maybe(churn),
            previous=maybe(earlier),
            projected=count,
            paired_dispatch=churn,
            next_shift=count,
            appointments=count,
            protected=count,
            fallback=boolean,
            board_s=number,
            forecast_s=number,
            max_ordinary_s=number,
            stages=array(record(name=identifier, seconds=number, elapsed=number))
            | {"minItems": 8, "maxItems": 8},
            first_incumbent_s=number,
            terms_revision=digest,
            aircraft=array(plane),
            comparison=method_array(peer),
        )
        | {
            "if": {"properties": {"penalty": {"type": "null"}}},
            "then": record(change={"type": "null"}, bound={"type": "null"}),
            "else": record(change=number, bound=count),
        },
        "economics/dispatch": record(
            **keys,
            id=digest,
            labor_revision=digest,
            material_revision=digest,
            source=digest,
            inspection_revision=digest,
            start=instant,
            end=instant,
            assignments=array(record(**assignment)),
            appointments=array(
                record(**assignment, phase={"enum": ["opening", "revalidation"]})
            ),
        ),
        "economics/forecast": record(
            **keys,
            scope=reporting_scope,
            total=count,
            offset=count,
            items=array(row) | {"maxItems": 50},
            next_offset=maybe(count),
        ),
    }


def forward_contracts():
    """The economic outcomes share a shape. Each reply pins its own arrival evidence."""
    from copy import deepcopy

    schemas = {
        k.replace("economics", "outlook", 1): deepcopy(v)
        for k, v in fleet_contracts().items()
    }

    def add(obj, **new):
        obj["required"].extend(new)
        obj["properties"].update(new)

    study = schemas["outlook/study"]["properties"]
    study["timeline"] = {"const": "outlook"}
    add(
        study["cases"]["items"],
        availability_revision=digest,
        open=count,
        placed=count,
        conditional=count,
        frozen=count,
        capped=count,
        overdue=count,
    )
    method = study["methods"]["items"]["properties"]
    for k in ("fallback_max", "initial_max", "recovery_max"):
        method[k] = maybe(number) | {
            "description": "Seconds, or null when this cohort did not include this type of run."
        }

    when = maybe({"anyOf": [day, instant]})
    counts = {"type": "object", "additionalProperties": count}
    prior = record(
        scene=identifier,
        cutoff=instant,
        ecd=when,
        used_at=maybe(instant),
        actual_arrival=when,
        capped=boolean,
        basis=identifier,
        scheduled=maybe(instant),
    )
    part = record(
        impact=identifier,
        soi=identifier,
        part=identifier,
        line=identifier,
        name=identifier,
        aircraft=identifier,
        ecd=when,
        used_at=maybe(instant),
        used=maybe(count),
        actual_arrival=when,
        need=maybe(instant),
        restricted=boolean,
        overdue=boolean,
        capped=boolean,
        basis=identifier,
        source_state=identifier,
        recorded_at=instant,
        effective_at=instant,
        successors=count,
        contingent=count,
        scheduled=maybe(instant),
        history=array(prior),
        risk=maybe(
            record(
                supplier_at=instant,
                booking_gap_minutes=maybe(count),
                forecast_milestone=maybe(instant),
                minimum_slip_minutes=maybe(count),
                minimum_aircraft_penalty_increase=maybe(count),
            )
        ),
        source_history=array(
            record(
                effective_at=instant, recorded_at=instant, status=identifier, ecd=when
            )
        ),
    ) | {
        "allOf": [
            {
                "if": record(capped={"const": True}),
                "then": record(
                    restricted={"const": True},
                    used_at=instant,
                    actual_arrival={"type": "null"},
                    basis={"const": "3-week cap"},
                ),
            },
            {
                "if": record(restricted={"const": False}),
                "then": record(used_at={"type": "null"}, capped={"const": False}),
            },
        ]
    }
    hold = record(
        aircraft=identifier,
        hold=identifier,
        recorded_at=instant,
        estimate=maybe(instant),
        scheduled=maybe(instant),
        affected=count,
    )
    availability = record(
        parts=array(part),
        holds=array(hold),
        conditional_by_aircraft=counts,
        conditional_sois=count,
        conditional_activities=count,
        conditional_id=digest,
        standby=names,
        restricted_now=counts,
        zone={"const": "America/New_York"},
        cap_days={"const": 21},
        cap_at=instant,
        policy=record(date_minute=count, overdue_minutes=maybe(count)),
    )
    keys = (
        "revision",
        "cutoff",
        "synthetic",
        "plan_id",
        "forecast_revision",
        "method",
        "scene",
        "shift_number",
        "credit_date",
    )
    schemas["outlook/parts"] = record(
        **{k: schemas["outlook"]["properties"][k] for k in keys},
        availability=availability,
        scope=schemas["outlook/forecast"]["properties"]["scope"],
        effect=maybe(
            record(
                impact=identifier,
                root=identifier,
                active=boolean,
                total=count,
                waiting_on_part=count,
                conditional=count,
                by_aircraft=counts,
                first=instant,
                last=instant,
                offset=count,
                next_offset=maybe(count),
                items=array(
                    record(
                        key=identifier,
                        aircraft=identifier,
                        start=instant,
                        end=instant,
                        via=maybe(identifier),
                        relation=identifier,
                        steps=count,
                        conditional=boolean,
                        committed=boolean,
                        other_impacts=array(identifier),
                        holds=array(identifier),
                    )
                ),
            )
        ),
    )
    from decision_contract import contract

    schemas["outlook/decisions"] = contract(
        {k: schemas["outlook"]["properties"][k] for k in keys}
    )
    for key, target in schemas.items():
        if key == "outlook/visits":
            target["properties"]["timeline"] = {"const": "outlook"}
            continue
        add(
            target,
            scenario={"const": "synthetic-arrival-outlook"},
            availability_revision=digest,
        )
    add(
        schemas["outlook"],
        availability=availability,
        placed=count,
        quality=maybe(
            record(
                full=boolean,
                lower=count,
                remaining=count,
                upper_bp=maybe(count),
                baseline_total=maybe(count),
                reduction=maybe(count),
                captured_bp=maybe(count)
                | {
                    "description": "Conservative share of possible improvement in basis points, only on fully priced comparisons."
                },
            )
        ),
    )
    add(schemas["outlook"]["properties"]["aircraft"]["items"], conditional_sois=count)
    row = schemas["outlook/forecast"]["properties"]["items"]["items"]
    add(row, conditional=boolean)
    row["allOf"].append(
        {
            "if": record(conditional={"const": True}),
            "then": record(status={"const": "Forecast"}),
        }
    )
    add(
        schemas["outlook/tracker"],
        live_parts=array(
            record(
                impact=identifier,
                soi=identifier,
                part=identifier,
                line=identifier,
                active=boolean,
                ecd=when,
                actual_arrival=when,
                recorded_at=instant,
                planned_at=maybe(instant),
                changed=boolean,
            )
        ),
    )
    job = schemas["outlook/job"]
    add(
        job,
        conditions=record(conditional=boolean, parts=array(part), holds=array(hold)),
    )
    for obj in [
        job["properties"]["node"],
        *(job["properties"][k]["items"] for k in ("predecessors", "successors")),
    ]:
        obj["properties"]["state"] = {
            "enum": list(
                dict.fromkeys(
                    [*obj["properties"]["state"]["enum"], "Conditional forecast"]
                )
            )
        }
    return schemas


def envelopes():
    def listing(kind, **more):
        return record(**identity, items=array(ref(kind)), **more)

    return {
        **fleet_contracts(),
        **forward_contracts(),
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


release_check = {"enum": ["unknown", "partial", "withheld"]}


def claim_event():
    evidence = dict(by=identifier, note=identifier | {"maxLength": 240})
    event = {
        "oneOf": [
            record(
                **evidence,
                action={"const": "report"},
                opening=identifier,
                plan=digest,
                job=identifier,
                cause={
                    "enum": [
                        "missing",
                        "delay",
                        "material",
                        "search",
                        "other",
                        "inspection",
                        "tool",
                        "access",
                    ]
                },
                reference=text
                | {
                    "maxLength": 80,
                    "description": "An SOI or evidence ID. Only feedback-only reasons allow an empty reference.",
                },
            ),
            record(
                **evidence,
                action={
                    "enum": [
                        "confirm",
                        "decline",
                        "acknowledge",
                        "approve",
                        "deny",
                        "reverse",
                    ]
                },
                id={"type": "integer", "minimum": 1},
            ),
        ]
    }
    report, response = event["oneOf"]
    observation = record(
        **evidence, action={"const": "observe"}, id={"type": "integer", "minimum": 1}
    )
    event["oneOf"].append(observation)
    for entry in (report, observation):
        entry["properties"].update(
            person=identifier,
            observed_minute=count | {"maximum": 479},
            release=release_check,
        )
    response["properties"]["release"] = release_check
    return event


def review_endpoint(performance_params):
    body = record(
        timeline={"enum": ["outlook", "economics"]}, scene=identifier, plan_id=digest
    )
    body["properties"].update(
        opening=identifier
        | {"description": "Opening to inspect, no later than scene."},
        level=identifier,
        unit=text,
        performance={
            "type": "object",
            "additionalProperties": text,
            "description": "For a score read, supply the same period and scope filters as the performance endpoint.",
        },
        event=claim_event(),
        version=count | {"description": "Current visible version, required to append."},
        journal=array({"allOf": [claim_event(), record(at=identifier)]})
        | {
            "maxItems": 48,
            "description": "Hosted synthetic tab only. Never send to a local journal.",
        },
    )
    keys = [
        {
            "name": name,
            "in": "query",
            "schema": body["properties"][name],
            "required": True,
        }
        for name in ("timeline", "plan_id", "scene")
    ]
    return {
        "get": {
            "summary": "Read closed performance and missed work without submitting any events",
            "parameters": keys
            + [p for p in performance_params if p["name"] != "scene"],
            "responses": {
                "200": {
                    "description": "Read-only period comparison without journal entries"
                }
            },
        },
        "post": {
            "summary": "Review a blocker or request a comparison with approved relief",
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": body | {"additionalProperties": False}
                    }
                },
            },
            "responses": {
                "200": {"description": "Synthetic review queue or reviewed results"}
            },
        },
    }


def review_reply():
    event = {"allOf": [claim_event(), record(at=identifier)]}
    desk = record(
        aircraft=identifier,
        team=maybe(identifier),
        mbu=maybe(identifier),
        superintendent=maybe(identifier),
    )
    case = record(
        id=count,
        job=identifier,
        soi=identifier,
        opening=identifier,
        plan=digest,
        affected=desk,
        source=maybe(desk),
        line=maybe(text),
        issue=text,
        lag=maybe(count),
        minutes=count,
        relieved=count,
        cause=identifier,
        reference=text,
        release=release_check,
        checks={"type": "object", "additionalProperties": release_check},
        bemsids=names,
        observations=array(
            record(
                serial={"type": "integer", "minimum": 1},
                history_index=count,
                observed_at=maybe(instant),
            )
        )
        | {"minItems": 1},
        recheck=boolean,
        observed_at=maybe(instant),
        **credit,
        routed_to=names,
        pending=names,
        history=array(event),
        outcome=identifier,
        status=identifier,
        reason=text,
        seen=boolean,
        decisions={"type": "object", "additionalProperties": identifier},
        resolution=maybe(identifier),
    )
    task = record(
        job=identifier,
        soi=identifier,
        aircraft=identifier,
        team=identifier,
        minutes=count,
        protected=boolean,
        outcome=identifier,
        start=instant,
        delayed=array(record(job=identifier, team=identifier)),
        reports=array(count),
        bemsids=names,
    )
    task["properties"].update(
        capture=record(at=instant, fact=identifier),
        reason_status={"enum": ["both", "signal", "reported", "needed"]},
    )
    task["if"] = {"properties": {"outcome": {"const": "Still open"}}}
    task["then"] = {"required": ["capture", "reason_status"]}
    period = maybe({"allOf": [ref("Period"), record(score=score)]})
    captured = dict(
        missed=count,
        reported=count,
        automatic_only=count,
        automatic_only_minutes=count,
        unresolved=count,
    )
    handoff = maybe(
        record(
            **captured,
            shifts=array(
                record(
                    scene=identifier,
                    plan_id=digest,
                    closed_at=instant,
                    **credit,
                    **captured,
                )
            ),
        )
    )
    return record(
        synthetic={"const": True},
        timeline=identifier,
        scene=identifier,
        plan_id=digest,
        version=count,
        policy=identifier,
        storage={"enum": ["tab", "local"]},
        appended=maybe(event),
    ) | {
        "oneOf": [
            record(
                cases=array(case),
                duties=array(task),
                closed=boolean,
                opening=identifier,
                opening_id=digest,
                level=identifier,
                unit=text,
                score=maybe(
                    record(raw=record(score=score), adjusted=record(score=score))
                ),
                miss_census=maybe(
                    record(
                        missed=count,
                        unresolved=count,
                        reported=count,
                        signal=count,
                        both=count,
                        needed=count,
                    )
                ),
                routes={"type": "object", "additionalProperties": names},
                labels={"type": "object", "additionalProperties": identifier},
                feedback_only={"type": "object", "additionalProperties": identifier},
                release_checks={"type": "object", "additionalProperties": identifier},
                reporters=names,
                openings=array(record(scene=identifier, **credit)),
            ),
            record(raw=period, adjusted=period, rechecks=count, handoff=handoff),
        ]
    }


def describe(paths):
    """Attach typed success and error responses to the documented REST surface."""
    gets = envelopes()
    assessment = review_reply()
    assessment["properties"]["appended"] = {"type": "null"}
    assessment["allOf"] = [assessment.pop("oneOf")[1]]
    gets["blocker-review"] = assessment
    posts = {
        "blocker-review": review_reply(),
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
    posts["ask"]["properties"]["section"] = {
        "enum": ["training", "blockers", "inspections", "command"]
    }
    posts["ask"]["properties"].update(
        decision_panel={"enum": ["overview", "interventions", "risk", "impact"]},
        observation_minute=count | {"maximum": 480},
        decision_revision=digest,
    )
    posts["ask"]["properties"]["study_revision"] = digest | {
        "description": "Present on method-selection answers. Match revision from the corresponding fleet study before combining evidence."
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
            if key not in ("reference/board", "economics/board", "outlook/board"):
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
