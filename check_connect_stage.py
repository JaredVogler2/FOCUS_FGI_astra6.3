"""Run WSGI against the staged service only. Called by package_connect.py."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator
from zoneinfo import ZoneInfo


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fetch(application, url):
    env = {}
    setup_testing_defaults(env)
    path = urlsplit(url)
    env.update(
        SCRIPT_NAME="/content/fgi-review",
        PATH_INFO=path.path,
        QUERY_STRING=path.query,
        REQUEST_METHOD="GET",
    )
    env["wsgi.input"] = BytesIO()
    reply = []

    def start(status, headers, exc_info=None):
        reply.append((status, dict(headers)))

    it = validator(application)(env, start)
    try:
        body = b"".join(it)
    finally:
        it.close()
    [(status, headers)] = reply
    require(
        status.startswith("200 ")
        and headers["X-FGI-Workspace"] == "synthetic-tab"
        and len(body) == int(headers["Content-Length"]),
        f"Request failed for {url}",
    )
    return body


def pages(app):
    require(sys.version_info[:2] == (3, 12), "Select the reviewed CPython 3.12 runtime")
    ZoneInfo("America/New_York")
    for route in (
        "/",
        "/customer",
        "/analytics",
        "/guide/index.html",
        "/api-docs/index.html",
    ):
        require(b"<html" in fetch(app, route).lower(), "Missing HTML at " + route)
    api = json.loads(fetch(app, "/openapi.json"))
    for route in ("/guide/openapi.json", "/api-docs/openapi.json"):
        require(
            api == json.loads(fetch(app, route)), "Published OpenAPI contract drift"
        )
    for route in (
        "/api/v1/snapshot?shift=night",
        "/api/v1/inspections?shift=day&elapsed=120",
        "/api/v1/rollup?level=team&unit=Systems",
    ):
        require(json.loads(fetch(app, route)), "Missing role data at " + route)
    print(
        "Verified role exercise, shift material, hierarchy and API documentation",
        flush=True,
    )


def timeline(app, name, model, expected):
    def read(path):
        return json.loads(fetch(app, "/api/v1/" + name + path))

    history = read("/runtime?scene=recovery")
    require(
        history["passed_count"] == history["ordinary_count"] == 5
        and len(history["runs"]) == 7,
        "Not every ordinary cutoff passed",
    )
    for run in history["runs"]:
        scene = run["scene"]
        query = "?scene=" + scene
        data = read(query)
        shift = read("/dispatch" + query)
        board = fetch(app, "/api/v1/" + name + "/board" + query)
        require(
            data["synthetic"]
            and data["plan_id"] == run["plan_id"] == shift["id"]
            and data["forecast_revision"] == run["forecast_revision"]
            and len(shift["assignments"]) + len(shift["appointments"])
            == run["display_rows"]
            and sha256(board).hexdigest() == model.row(scene)["board"],
            "Board mismatch for " + name + "/" + scene,
        )
        if name == "outlook":
            require(
                data["open"] == data["placed"] == run["open"] and not data["blocked"],
                "Forward forecast has missing placements",
            )
        if scene == "busy":
            require(data["open"] == expected, "Wrong synthetic study size")
            qa = read("/forecast" + query + "&level=team&unit=qa")
            work = read("/forecast" + query + "&level=team&unit=work")
            require(
                qa["total"] + work["total"] == expected
                and qa["scope"]["next_shift"] + work["scope"]["next_shift"]
                == data["next_shift"],
                "Reporting scope mismatch",
            )
    print(
        f"Verified {name}, seven complete board hashes, reporting and run history",
        flush=True,
    )


def check():
    require(
        sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
        "Run through package_connect.py with isolation",
    )
    here = Path.cwd()
    sys.path.insert(0, str(here))
    import connect_review
    import fleet_release
    import forward_release

    require(
        Path(connect_review.__file__).resolve().parent == here,
        "Unexpected external import",
    )
    app = connect_review.app
    pages(app)
    timeline(app, "outlook", forward_release.replay(), 50000)
    timeline(app, "economics", fleet_release.replay(), 50000)
    for path, expected, count in (
        ("economics", "control", 49),
        ("outlook", "outlook", 19),
    ):
        study = json.loads(fetch(app, f"/api/v1/{path}/study"))
        require(
            study["timeline"] == expected
            and len(study["cases"]) == count
            and len(study["methods"]) == 6,
            "Missing or mismatched study evidence",
        )


if __name__ == "__main__":
    check()
