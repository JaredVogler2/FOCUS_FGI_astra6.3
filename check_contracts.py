"""Optional validation of serialized responses against the served OpenAPI 3.1 schemas."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from jsonschema import Draft202012Validator, FormatChecker

from demo_shifts import SHIFTS
from workspace import App, schema


def check(app):
    api = schema()
    checked_responses = 0

    def validator(method, route):
        content = api["paths"]["/api/v1/" + route][method]["responses"]["200"][
            "content"
        ]
        definitions = {
            "components": api["components"],
            **content["application/json"]["schema"],
        }
        Draft202012Validator.check_schema(definitions)
        return Draft202012Validator(definitions, format_checker=FormatChecker())

    def inspect(method, route, body):
        nonlocal checked_responses
        data = json.loads(json.dumps(body, allow_nan=False))
        error = next(validator(method, route).iter_errors(data), None)
        if error is not None:
            raise ValueError(
                f"{method} {route} {error.json_path}: {error.message[:180]}"
            )
        checked_responses += 1
        return data

    for item in api["components"]["schemas"].values():
        Draft202012Validator.check_schema(item)
    for name in SHIFTS:
        active = app.view(name)
        (job, *_) = active.data["frozen"]["assignments"]
        fields = dict(
            job=job["soi"], actor=job["crew"][0], revision=active.data["revision"]
        )
        for resource, payload in (
            (
                "reviews",
                dict(
                    fields, kind="Duration", observed=105, note="Check standard time."
                ),
            ),
            ("handoffs", dict(fields, state="Acknowledged", version=0)),
            ("ask", dict(question="How is this shift doing?", elapsed=150)),
        ):
            inspect("post", resource, active.write("/api/v1/" + resource, payload))
        for path, item in api["paths"].items():
            route = path.removeprefix("/api/v1/")
            if (
                "get" not in item
                or route.startswith("reference/")
                or route in ("economics/board", "outlook/board")
            ):
                continue
            q = (
                {"bemsid": job["bemsids"][0], "soi": job["soi"]}
                if route == "labor"
                else {}
            )
            if route == "blocker-review":
                q = dict(
                    timeline="economics",
                    scene="busy",
                    plan_id=active.read("/api/v1/economics", dict(scene="busy"))[
                        "plan_id"
                    ],
                )
            if route in ("economics/job", "outlook/job"):
                q = {"key": "A13-0141"}
            inspect("get", route, active.read(path.replace("{id}", job["soi"]), q))
        for route, q in (
            ("tracker", dict(elapsed="479", level="mbu", unit="Assembly")),
            ("priorities", dict(elapsed="360", view="attention")),
            ("closure", dict(level="team", unit="Structures")),
            ("rollup", dict(period="day", date="2031-03-13", duty="3")),
            ("rollup", dict(period="day", date="2031-04-05")),
            ("etracs", dict(elapsed=359)),
            ("inspections", dict(elapsed=360)),
            ("reference", dict(sample="current", scene="quiet")),
            ("reference", dict(sample="inspections", scene="removal")),
        ):
            inspect("get", route, active.read("/api/v1/" + route, q))
    for scene in ("initial", "quiet", "busy", "late", "fallback", "recovery"):
        data = inspect(
            "get", "economics", app.read("/api/v1/economics", dict(scene=scene))
        )
        if data["penalty"] is None:
            plane = next(
                x
                for x in data["aircraft"]
                if x["status"] == "in_scope" and x["penalty"] is None
            )
            plane["delay_480"] = 0
            if validator("get", "economics").is_valid(data):
                raise ValueError("An unpriced finish acquired a zero-cost delay")
            plane["delay_480"] = None
            data["change"] = 0
            if validator("get", "economics").is_valid(data):
                raise ValueError("An unpriced total acquired a paired saving")
    name = "economics/performance"
    for q in (
        dict(scene="initial"),
        dict(scene="quiet", period="day", date="2031-01-01"),
        dict(
            scene="recovery",
            period="range",
            start="2031-01-02",
            end="2031-01-03",
            group="superintendent",
        ),
    ):
        measured = inspect("get", name, app.read("/api/v1/" + name, q))
        if q["scene"] == "quiet":
            measured["results"]["score"] = 100
            if validator("get", name).is_valid(measured):
                raise ValueError("Scored an incomplete reporting period")
    for panel in ("overview", "interventions", "impact", "risk"):
        for scene in ("initial", "busy", "late", "recovery"):
            query = dict(panel=panel, scene=scene)
            data = inspect(
                "get", "outlook/decisions", app.read("/api/v1/outlook/decisions", query)
            )
            if not data["study"]["available"]:
                raise ValueError("Missing verified decision evidence")
        data["authority"] = "dispatch"
        if validator("get", "outlook/decisions").is_valid(data):
            raise ValueError("A decision response cannot authorize dispatch")
    for name in ("economics/study", "outlook/study"):
        d = inspect(
            "get",
            name,
            app.read("/api/v1/" + name, dict(cohort="unseen", against="delay")),
        )
        unknown = next(x for x in d["cases"] if x["selected"] is None)
        unknown["total_change"] = 0
        if validator("get", name).is_valid(d):
            raise ValueError("An unknown total acquired a study change")
        unknown["total_change"] = None
        unknown["quality"]["captured_bp"] = 10000
        if validator("get", name).is_valid(d):
            raise ValueError(
                "A partial forecast acquired a fleet improvement percentage"
            )
        unknown["quality"]["captured_bp"] = None
        known = next(x for x in d["cases"] if x["selected"] is not None)
        known["quality"]["full"] = False
        if validator("get", name).is_valid(d):
            raise ValueError("A complete forecast lost its bound coverage")
        known["quality"]["full"] = True
        known["partial_change"] = known["total_change"]
        if validator("get", name).is_valid(d):
            raise ValueError("A complete case acquired a partial gain")
    for elapsed in (0, 479, 480):
        name = "economics/tracker"
        data = inspect(
            "get",
            name,
            app.read("/api/v1/" + name, dict(scene="busy", elapsed=elapsed)),
        )
        if elapsed < 480:
            data["score"] = 0
            if validator("get", name).is_valid(data):
                raise ValueError("A provisional tracker received a final score")
        else:
            data["elapsed"] = 479
            if validator("get", name).is_valid(data):
                raise ValueError("Shift could close before the adjacent cutoff")
    graph = inspect(
        "get",
        "economics/job",
        app.read("/api/v1/economics/job", dict(scene="busy", key="A13-0141")),
    )
    if graph["node"]["state"] != "Blocked" or graph["node"]["line_number"] != "0013":
        raise ValueError("Missing blocked SOI evidence")
    for focus in ("protected", "critical", "development", "unknown"):
        inspect(
            "get",
            "economics/forecast",
            app.read("/api/v1/economics/forecast", dict(scene="busy", focus=focus)),
        )
    inspect(
        "get",
        "economics/forecast",
        app.read("/api/v1/economics/forecast", dict(scene="busy", q="SIM-PART")),
    )
    blocked = inspect(
        "get",
        "economics/forecast",
        app.read("/api/v1/economics/forecast", dict(scene="busy", status="Blocked")),
    )
    blocked["items"][0]["reason"] = None
    if validator("get", "economics/forecast").is_valid(blocked):
        raise ValueError("A blocked SOI without a reason passed")
    for cut in ("initial", "busy", "late", "removal", "recovery"):
        inspect("get", "outlook", app.read("/api/v1/outlook", dict(scene=cut)))
        inspect(
            "get", "outlook/parts", app.read("/api/v1/outlook/parts", dict(scene=cut))
        )
    info = inspect(
        "get", "outlook/parts", app.read("/api/v1/outlook/parts", dict(scene="busy"))
    )
    cap = next(p for p in info["availability"]["parts"] if p["capped"])
    cap["used_at"] = None
    if validator("get", "outlook/parts").is_valid(info):
        raise ValueError("Capped part is missing the date used")
    info = inspect(
        "get", "outlook/parts", app.read("/api/v1/outlook/parts", dict(scene="removal"))
    )
    info["availability"]["parts"][0]["used_at"] = info["cutoff"]
    if validator("get", "outlook/parts").is_valid(info):
        raise ValueError("Actual arrival combined with a projected date")
    linked = inspect(
        "get",
        "outlook/parts",
        app.read("/api/v1/outlook/parts", dict(scene="busy", impact="SIM-LONG")),
    )
    if not linked["effect"]["waiting_on_part"]:
        raise ValueError("Missing linked jobs")
    del linked["effect"]["items"][0]["holds"]
    if validator("get", "outlook/parts").is_valid(linked):
        raise ValueError("Missing independent hold evidence")
    assigned = inspect(
        "get",
        "outlook/forecast",
        app.read("/api/v1/outlook/forecast", dict(status="Committed")),
    )
    assigned["items"][0]["conditional"] = True
    if validator("get", "outlook/forecast").is_valid(assigned):
        raise ValueError("A conditional firm assignment passed")
    for timeline in ("outlook", "economics"):
        route = timeline + "/visits"
        visits = inspect(
            "get", route, app.read("/api/v1/" + route, dict(scene="quiet"))
        )
        visit_schema = validator("get", route)
        first = visits["visits"][0]
        for item, key, value in (
            (visits, "plan_id", "internal"),
            (first, "line", "private"),
            (first["opening"], "crew", []),
        ):
            item[key] = value
            if visit_schema.is_valid(visits):
                raise ValueError("Private fields in a customer visit were accepted")
            del item[key]
        route = timeline + "/inspections"
        checks = inspect(
            "get",
            route,
            app.read("/api/v1/" + route, dict(scene="quiet", level="team", unit="qa")),
        )
        visit = next(
            x["opening"] for x in checks["checks"] if x["opening"]["status"] == "firm"
        )
        visit["crew"] = []
        if validator("get", route).is_valid(checks):
            raise ValueError("Firm internal appointment without an inspector")
        visit["status"] = "recorded"
        if validator("get", route).is_valid(checks):
            raise ValueError("Appointment window masquerading as a recorded event")
        route = timeline + "/training"
        training = inspect(
            "get", route, app.read("/api/v1/" + route, dict(scene="busy", window="day"))
        )
        first = training["packages"][0]
        if not first["people"] or training["complete_cost"] != (timeline == "outlook"):
            raise ValueError("Wrong training scope or price coverage")
        del first["people"][0]["coverage"]
        if validator("get", route).is_valid(training):
            raise ValueError("A course without substitution evidence passed")
    view = app.read("/api/v1/outlook", dict(scene="busy"))
    packet = dict(timeline="outlook", scene="busy", plan_id=view["plan_id"])
    review = inspect(
        "post", "blocker-review", app.write("/api/v1/blocker-review", packet)
    )
    period = inspect(
        "post",
        "blocker-review",
        app.write(
            "/api/v1/blocker-review", packet | dict(performance={"period": "shift"})
        ),
    )
    readonly = inspect(
        "get",
        "blocker-review",
        app.read("/api/v1/blocker-review", packet | dict(period="shift")),
    )
    if readonly != period:
        raise ValueError("GET result differs from journal read")
    readonly["appended"] = {}
    if validator("get", "blocker-review").is_valid(readonly):
        raise ValueError("Read-only scores allowed an append")
    if period["handoff"]["automatic_only"] != review["miss_census"]["missed"]:
        raise ValueError("The untouched shift contains unexpected reports")
    del period["handoff"]["shifts"][0]["plan_id"]
    if validator("post", "blocker-review").is_valid(period):
        raise ValueError("Unbound handoff count")
    missed = next(x for x in review["duties"] if x["outcome"] == "Still open")
    event = dict(
        action="report",
        by="Assigned mechanic",
        person=missed["bemsids"][0],
        opening=review["opening"],
        plan=review["opening_id"],
        job=missed["job"],
        cause="missing",
        reference="",
        release="partial",
        observed_minute=70,
        note="Check synthetic network",
    )
    logged = inspect(
        "post",
        "blocker-review",
        app.write(
            "/api/v1/blocker-review",
            packet | dict(version=review["version"], event=event),
        ),
    )
    if logged["cases"][0]["relieved"] or logged["cases"][0]["source"]:
        raise ValueError("Unresolved feedback changed the score or assigned an owner")
    observed = inspect(
        "post",
        "blocker-review",
        app.write(
            "/api/v1/blocker-review",
            packet
            | dict(
                version=logged["version"],
                event=dict(
                    action="observe",
                    id=logged["cases"][0]["id"],
                    by="Manager",
                    note="Earlier step observed",
                    observed_minute=225,
                    release="partial",
                ),
            ),
        ),
    )
    (entry,) = observed["cases"]
    if len(entry["observations"]) != 2 or entry["relieved"] or entry["recheck"]:
        raise ValueError("Follow-up changed feedback or duplicated the report")
    del entry["observations"][1]["serial"]
    if validator("post", "blocker-review").is_valid(observed):
        raise ValueError("Missing team observation serial")
    broken = next(x for x in logged["duties"] if x["job"] == missed["job"])
    del broken["capture"]
    if validator("post", "blocker-review").is_valid(logged):
        raise ValueError("Missing automatic close evidence")
    del review["duties"][0]["minutes"]
    if validator("post", "blocker-review").is_valid(review):
        raise ValueError("Missing frozen review effort")
    for key in ("A13-0142", "A29-0141"):
        inspect("get", "outlook/job", app.read("/api/v1/outlook/job", dict(key=key)))
    for minute in (0, 464, 465, 480):
        inspect(
            "get",
            "outlook/tracker",
            app.read("/api/v1/outlook/tracker", dict(elapsed=minute)),
        )
    if app.reference.home:
        inspect(
            "get",
            "reference/closure",
            app.read("/api/v1/reference/closure", {"scene": "quiet"}),
        )
    dispatch = inspect("get", "dispatch", app.read("/api/v1/dispatch", {}))
    dispatch["items"][0]["crew"] = []
    if validator("get", "dispatch").is_valid(dispatch):
        raise ValueError("An empty dispatch crew passed")
    customer = app.read("/api/v1/customer", {})
    customer["fleet"][0]["cost"] = 0
    if validator("get", "customer").is_valid(customer):
        raise ValueError("The customer schema admitted internal costs")
    inspections = app.read("/api/v1/inspections/customer", {})
    inspections["items"][0]["crew"] = ["Technician"]
    if validator("get", "inspections/customer").is_valid(inspections):
        raise ValueError("Customer inspection projection leaked a crew")
    print(
        f"PASS {checked_responses} serialized responses across {len(SHIFTS)} shifts and twenty-five rejected mutations"
    )


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        check(App(Path(tmp) / "api.db", os.getenv("FGI_REFERENCE")))
