"""OpenAPI response definition for forecast decisions and provisional observations."""

from contracts import (
    record,
    maybe,
    array,
    identifier as name,
    digest,
    instant,
    credit,
    number,
    count,
    boolean,
    text,
    staff,
    names,
    score,
)
from decision_service import VERSION, PANELS
from decision_data import IMPACTS, STUDY
from interventions import ORDER


def contract(keys, *, personnel_optional=False):
    integer = {"type": "integer"}
    delta = maybe(integer)
    percent = maybe(count | {"maximum": 100})
    tiers = {"enum": list(ORDER)}
    histogram = {"type": "object", "additionalProperties": count}
    cause = record(tier=tiers, owner=name, cause=name, count=count)
    summary = record(
        scene=name,
        cutoff=instant,
        **credit,
        aircraft=count,
        unknown=names,
        priced=count,
        total=maybe(count),
        subtotal=maybe(count),
    )
    trial = record(
        id={"const": STUDY},
        available=boolean,
        revision=maybe(digest),
        issue=maybe(name),
    ) | {
        "if": record(available={"const": True}),
        "then": record(revision=digest, issue={"type": "null"}),
        "else": record(revision={"type": "null"}, issue=name),
    }
    common = record(
        **keys,
        contract={"const": VERSION},
        panel={"enum": list(PANELS)},
        elapsed=count | {"maximum": 480},
        asof=instant,
        closed=boolean,
        has_following=boolean,
        organization_model=name,
        units=record(team=names, superintendent=names, mbu=names),
        paths=array(record(**staff)),
        level={"enum": ["team", "mbu", "fgi", "superintendent"]},
        unit=text,
        filter=text,
        q=text,
        aircraft=text,
        authority={"const": "read-only"},
        economic_scope={"const": "fleet"},
        policy=record(response_minutes=count, refresh_minutes=count),
        study=trial,
        fleet=record(
            history=array(summary),
            previous=maybe(name),
            difference=delta,
            added=names,
            exited=names,
        ),
        runtime=record(
            board_s=number,
            forecast_s=number,
            fallback=boolean,
            ordinary=boolean,
            passed=maybe(boolean),
            open=count,
            display_rows=count,
        ),
        selection=record(
            aircraft=names,
            open=maybe(count),
            commitments=count,
            protected=count,
            due=count,
            counts=record(**{k: count for k in ORDER}),
            causes=array(cause),
        ),
    )
    action = record(
        job=name,
        soi=name,
        line=maybe(name),
        aircraft=name,
        team=name,
        bemsids=names,
        start=instant,
        end=instant,
        protected=boolean,
        state=name,
        due=boolean,
        waiting_for=names,
        etracs=names,
        waiting_jobs=names,
        slack=maybe(count),
        tier=tiers,
        cause=name,
        report_cause=maybe({"enum": ["material", "inspection", "tool", "missing"]}),
        owner=name,
        action=name,
        remaining=integer,
        respond_by=maybe(instant),
        response_minutes=delta,
        evidence=maybe(
            record(
                source=name,
                label=name,
                recorded=instant,
                effective=instant,
                age=count,
                stale=boolean,
                estimate=maybe(instant),
            )
        ),
        confirmed_at=maybe(instant),
        finish=maybe(instant),
        scenario=maybe(name),
        delta=delta,
        alternatives=count,
    )
    if personnel_optional:
        # Only the separate trusted service redacts personnel from some reads.
        action["required"].remove("bemsids")
    movement = record(
        aircraft=name, minutes=integer, before=instant, after=instant, delta=delta
    )
    impact = record(
        key=name,
        case=name,
        label=name,
        kind={"enum": list(IMPACTS)},
        parent=maybe(name),
        team=name,
        aircraft=name,
        minutes=count,
        tool=maybe(name),
        rework=boolean,
        children=count,
        conditional=boolean,
        start=instant,
        ready=instant,
        alternative_start=maybe(instant),
        material=maybe(
            record(
                impact=name,
                part=name,
                line=name,
                ecd=name,
                used=instant,
                capped=boolean,
            )
        ),
        before=instant,
        after=maybe(instant),
        verified=boolean,
        reason=maybe(name),
        changes=maybe(count),
        exchanges=maybe(count),
        delta=delta,
        total=maybe(count),
        differences=array(movement),
    ) | {
        "if": record(verified={"const": False}),
        "then": record(delta={"type": "null"}, total={"type": "null"}, reason=name),
    }

    def page(item):
        return record(
            count=count,
            offset=count,
            next_offset=maybe(count),
            items=array(item) | {"maxItems": 20},
        )

    def stats(value):
        return dict(
            p50=maybe(value), p90=maybe(value), hold_pct=percent, on_time_pct=percent
        )

    path = record(
        name=name,
        label=name,
        weight=count,
        assumptions=count,
        changed=count,
        exchanges=count,
        later=count,
        last=instant,
        total=maybe(count),
        delta=delta,
    )
    driver = record(
        name=name,
        weight=count,
        label=name,
        slip=count,
        finish=instant,
        penalty=maybe(count),
    )
    per = record(
        **stats(instant),
        aircraft=name,
        finish=instant,
        price=maybe(count),
        target=maybe(instant),
        p90_slip=delta,
        drivers=array(driver),
    )
    risk = maybe(
        record(
            fleet=record(
                cost=record(**stats(count)),
                last=record(**stats(instant)),
                all_hold_pct=percent,
                paths=array(path),
            ),
            aircraft=array(per),
        )
    )
    closed = record(
        **credit,
        scene=name,
        cutoff=instant,
        closed_at=instant,
        planned=count,
        earned=count,
        score=score,
        unresolved=count,
        **{k: maybe(count) for k in "BEPXS"},
    )
    return common | {
        "if": record(closed={"const": True}),
        "then": record(elapsed={"const": 480}, has_following={"const": True}),
        "else": record(elapsed=count | {"maximum": 479}),
        "oneOf": [
            record(
                panel={"const": "overview"},
                scores=array(closed),
                priority=array(action),
                biggest=array(impact),
                earlier=array(movement),
                later=array(movement),
                exposure=array(record(aircraft=name, price=maybe(count))),
                risk=risk,
            ),
            record(
                panel={"const": "interventions"}, buckets=histogram, page=page(action)
            ),
            record(
                panel={"const": "impact"}, buckets=histogram, page=maybe(page(impact))
            ),
            record(panel={"const": "risk"}, risk=risk),
        ],
    }
