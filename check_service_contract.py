"""Optional JSON Schema and HTTP checks against the private rehearsal API."""

from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator, FormatChecker

from etrac import minute
from forward_release import replay
from service_lab.access import Grant
from service_lab.contract import schema
from service_lab.http import Application, GET, POST
from service_lab.ledger import Ledger
from service_lab.manifest import checkpoints
from service_lab.service import Service
from service_lab.worker import promote


def check(store, model):
    document = schema()
    server = Service(
        store,
        model,
        {
            "manager": Grant("manager"),
            "agent": Grant("consumer"),
            "lead": Grant("lead", "work"),
            "worker": Grant("mechanic", "work", "SIM-P461"),
        },
        lambda: now,
    )
    app = Application(server)
    valid = 0
    invalid = 0
    operations = set()
    validators = {}
    for definition in document["components"]["schemas"].values():
        Draft202012Validator.check_schema(definition)

    def validate(spec, value, expected=True):
        nonlocal valid, invalid
        if id(spec) not in validators:
            validators[id(spec)] = Draft202012Validator(
                {"components": document["components"], **spec},
                format_checker=FormatChecker(),
            )
        err = next(validators[id(spec)].iter_errors(value), None)
        if expected:
            if err:
                raise ValueError(f"{err.json_path} {err.message[:140]}")
            valid += 1
        else:
            if not err:
                raise ValueError("A mutated envelope passed")
            invalid += 1

    def call(route, user="manager", payload=None, *, expected=200):
        path, _, query = route.partition("?")
        method = "get" if payload is None else "post"
        op = document["paths"][path][method]
        operations.add(op["operationId"])
        if payload is not None and expected == 200:
            validate(
                op["requestBody"]["content"]["application/json"]["schema"], payload
            )
        body = b"" if not payload else json.dumps(payload).encode()
        status = []
        raw = b"".join(
            app(
                {
                    "REMOTE_USER": user,
                    "fgi.write_authorized": True,
                    "PATH_INFO": path,
                    "QUERY_STRING": query,
                    "REQUEST_METHOD": method.upper(),
                    "CONTENT_TYPE": "application/json",
                    "wsgi.input": BytesIO(body),
                    "CONTENT_LENGTH": str(len(body)),
                },
                lambda s, h: status.append(int(s[:3])),
            )
        )
        if status != [expected]:
            raise ValueError((path, status, raw[:100]))
        response = json.loads(raw)
        shape = op["responses"]["200" if expected == 200 else "default"]["content"][
            "application/json"
        ]["schema"]
        validate(shape, response)
        return shape, response

    now = minute(model.row("busy")["cutoff"]) + 360
    promote(store, model, "busy", checkpoints(model, "busy"), 0, lambda: now)
    for path in GET:
        call(path)
    shape, status = call("/api/v1/status", "agent")
    for key in (
        "contract",
        "plan_id",
        "availability_revision",
        "forecast_revision",
        "publication",
        "asof",
        "valid_until",
    ):
        validate(shape, {k: v for k, v in status.items() if k != key}, False)
    envelope, board = call("/api/v1/outlook/dispatch", "agent")
    board["data"]["assignments"][0]["bemsids"] = ["SIM-P401"]
    validate(envelope, board, False)
    call("/api/v1/reasons", "agent", expected=403)
    event = dict(
        action="report", job="A14-0001", note="Synthetic example", cause="material"
    )
    cmd = dict(
        plan_id=status["plan_id"], epoch=1, version=0, key="synthetic-01", event=event
    )
    call("/api/v1/reasons", "worker", cmd)
    call("/api/v1/reasons", "lead")
    spec = document["paths"]["/api/v1/reasons"]["post"]["requestBody"]["content"][
        "application/json"
    ]["schema"]
    for changed in (
        {"team": "qa"},
        {"role": "manager"},
        {"by": "Shift lead"},
        {"person": "SIM-P401"},
        {"minutes": 30},
    ):
        payload = cmd | {"event": event | changed}
        validate(spec, payload, False)
        call("/api/v1/reasons", "worker", payload, expected=400)
    for user in ("manager", "agent", "lead"):
        for panel in (
            ("interventions",)
            if user == "lead"
            else ("overview", "interventions", "impact", "risk")
        ):
            entry = call("/api/v1/outlook/decisions?panel=" + panel, user)
            validate(entry[0], entry[1] | {"status": "expired"}, False)
    call(
        "/runs",
        "agent",
        dict(
            agent_name="fgi-guide",
            input=[dict(parts=[dict(content="Forecast risk A29")])],
        ),
    )
    call("/runs", "agent", dict(agent_name="other", input=[]), expected=400)
    call("/api/v1/audit")
    now += 480
    call("/api/v1/outlook/dispatch", "agent", expected=503)
    call("/api/v1/status")
    assert len(operations) == len(GET) + len(POST)
    print(
        f"PASS private contract, {len(operations)} operations, {valid} messages, {invalid} rejected mutations"
    )


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        store = Ledger(Path(directory) / "ledger.db")
        store.initialize()
        check(store, replay())
