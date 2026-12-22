"""Run WSGI against the staged service only. Called by package_connect.py."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from threading import Barrier
from time import perf_counter
from urllib.parse import urlsplit
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator
from zoneinfo import ZoneInfo


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fetch(application, url, byte_range=None):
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
    if byte_range:
        env["HTTP_RANGE"] = byte_range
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
        status.startswith("206 " if byte_range else "200 ")
        and headers["X-FGI-Workspace"] == "synthetic-tab"
        and headers.get("X-FGI-Release")
        == "connect-bundle/" + Path("review-commit.txt").read_text().strip()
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
        "/walkthrough.html",
        "/guide/index.html",
        "/api-docs/index.html",
    ):
        require(b"<html" in fetch(app, route).lower(), "Missing HTML at " + route)
    require(fetch(app, "/walkthrough.vtt").startswith(b"WEBVTT"), "Missing captions")
    movie = fetch(app, "/walkthrough.mp4", "bytes=0-11")
    require(len(movie) == 12 and movie[4:8] == b"ftyp", "Video seeking failed")
    api = json.loads(fetch(app, "/openapi.json"))
    for route in ("/guide/openapi.json", "/api-docs/openapi.json"):
        require(
            api == json.loads(fetch(app, route)), "Published OpenAPI contract drift"
        )
    private = json.loads(fetch(app, "/api-docs/service-openapi.json"))
    require(
        private == json.loads(fetch(app, "/guide/service-openapi.json"))
        and "/api/v1/changes" in private["paths"]
        and "/api/v1/changes" not in api["paths"],
        "Documentation mixed the public and private API contracts",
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
            if name == "outlook":
                for panel in ("overview", "interventions", "impact", "risk"):
                    decision = read("/decisions" + query + "&panel=" + panel)
                    require(
                        decision["plan_id"] == data["plan_id"]
                        and decision["selection"]["commitments"] == data["next_shift"]
                        and decision["study"]["available"] is True,
                        "Incomplete command view",
                    )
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


def peak_mib():
    """High water mark for this one worker. RSS units vary by host."""
    if not sys.platform.startswith(("linux", "darwin")):
        return None
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (1024**2 if sys.platform == "darwin" else 1024), 2)


def measure(read, paths, *, overlap=False):
    """Exercise a fixed set of independent GETs. Keep only hashes and metrics."""
    start = Barrier(len(paths), timeout=60) if overlap else None

    def one(path):
        if start:
            start.wait()
        before = perf_counter()
        body = read(path)
        duration = perf_counter() - before
        return dict(
            seconds=round(duration, 6),
            bytes=len(body),
            sha256=sha256(body).hexdigest(),
        )

    before = perf_counter()
    if overlap:
        with ThreadPoolExecutor(max_workers=len(paths)) as pool:
            rows = list(pool.map(one, paths))
    else:
        rows = [one(p) for p in paths]
    return dict(
        wall_s=round(perf_counter() - before, 6),
        peak_worker_mib=peak_mib(),
        reads=dict(zip(paths, rows, strict=True)),
    )


def same_responses(reference, observed):
    def contents(probe):
        return {p: (r["bytes"], r["sha256"]) for p, r in probe["reads"].items()}

    require(contents(reference) == contents(observed), "Response changed across reads")


def profile(app, model, import_s):
    """One fresh process, a role burst, then warm reads. No network or solving."""

    def read(path):
        return fetch(app, "/api/v1/" + path)

    board = ["outlook?scene=busy", "outlook/board?scene=busy"]
    roles = [
        "outlook/tracker?scene=busy&elapsed=360",
        "outlook/parts?scene=busy&impact=SIM-LONG",
        "outlook/forecast?scene=busy&level=team&unit=qa",
        "outlook/performance?scene=recovery",
    ]
    analysis = [
        "outlook/runtime?scene=recovery",
        "outlook/study",
        "economics/study",
    ]
    panels = [
        "outlook/decisions?scene=busy&elapsed=360&panel=" + panel
        for panel in ("overview", "interventions", "impact", "risk")
    ]
    first = measure(read, board)
    # Only access the model after the initial cold requests.
    replay = model()
    row = replay.row("busy")
    require(
        first["reads"][board[1]]["sha256"] == row["board"]
        and row["inputs"]["open"] == row["placed"] == 50000,
        "Incomplete or unmatched board",
    )
    burst = measure(read, roles, overlap=True)
    reports = measure(read, analysis)
    panel_burst = measure(read, panels, overlap=True)
    warm = measure(read, board)
    serial_roles = measure(read, roles)
    warm_burst = measure(read, roles, overlap=True)
    warm_reports = measure(read, analysis)
    panel_serial = measure(read, panels)
    panel_warm = measure(read, panels, overlap=True)
    for initial, again in [
        (first, warm),
        (serial_roles, burst),
        (serial_roles, warm_burst),
        (reports, warm_reports),
        (panel_serial, panel_burst),
        (panel_serial, panel_warm),
    ]:
        same_responses(initial, again)
    return dict(
        scope="local synthetic WSGI reads only",
        python=sys.version.split()[0],
        platform=sys.platform,
        import_s=round(import_s, 6),
        plan=row["plan_id"],
        measurement_commit=replay.run_info["commit"],
        open=row["inputs"]["open"],
        peak_worker_mib=peak_mib(),
        threads=len(roles),
        first=first,
        first_parallel_roles=burst,
        first_reports=reports,
        first_parallel_panels=panel_burst,
        warm_parallel_panels=panel_warm,
        warm_serial_panels=panel_serial,
        warm=warm,
        warm_serial_roles=serial_roles,
        warm_parallel_roles=warm_burst,
        warm_reports=warm_reports,
    )


def check():
    require(
        sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
        "Run through package_connect.py with isolation",
    )
    here = Path.cwd()
    sys.path.insert(0, str(here))
    before = perf_counter()
    import connect_review
    import fleet_release
    import forward_release

    elapsed = perf_counter() - before

    require(
        Path(connect_review.__file__).resolve().parent == here,
        "Unexpected external import",
    )
    app = connect_review.app
    if sys.argv[1:] == ["--profile"]:
        metrics = profile(app, forward_release.replay, elapsed)
        print(json.dumps(metrics))
        return
    require(not sys.argv[1:], "Unexpected options")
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
