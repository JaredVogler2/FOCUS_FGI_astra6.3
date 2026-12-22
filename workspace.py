"""Synthetic FGI HTTP workspace. No production connectors or dispatch writes."""

import argparse
from base64 import b64encode
from hashlib import sha256
import json
import re
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4

import contracts
from decision_service import FILTERS as DECISION_FILTERS, PANELS
import etrac
import fleet_release
from fleet_results import FILTERS as PERFORMANCE_FILTERS
import inspection_view
import workforce
from demo_shifts import SHIFTS, SPAN
from knowledge import Network
from management import (
    rollup,
    mechanic_records,
    priority_records,
    scoped_progress,
    selected_close,
)
from operations import customer, observe, snapshot
from reference_view import ReferenceView
from shift_calendar import describe
from shift_cycle import Archive
from worklog import RECIPIENTS, ROUTES, TRANSITIONS, Conflict, Log

WEB = Path(__file__).parent / "web"
WALKTHROUGH = {
    "/walkthrough.html": "text/html",
    "/walkthrough.css": "text/css",
    "/walkthrough.js": "text/javascript",
    "/walkthrough.vtt": "text/vtt",
    "/walkthrough.webp": "image/webp",
    "/walkthrough.mp4": "video/mp4",
    "/video-qr.png": "image/png",
    "/shift-card.pdf": "application/pdf",
}


def video_range(header, length):
    """One HTTP byte range for a phone player. Return start and exclusive stop."""
    match = re.fullmatch(r"bytes=([0-9]{0,18})-([0-9]{0,18})", header.strip(), re.I)
    if not match or not any(match.groups()):
        return None
    left, right = match.groups()
    if left:
        start = int(left)
        stop = min(length, int(right) + 1) if right else length
    else:
        start, stop = max(0, length - int(right)), length
    return (start, stop) if start < stop else None


def walkthrough_blocks(source, start, stop):
    """Serve only the requested bytes. A closed WSGI iterator releases the file."""
    with source.open("rb") as stream:
        stream.seek(start)
        while start < stop:
            block = stream.read(min(256 * 1024, stop - start))
            if not block:
                break
            yield block
            start += len(block)


DOC_MIME = {
    ".html": "text/html",
    ".css": "text/css",
    ".js": "text/javascript",
    ".json": "application/json",
    ".csv": "text/csv",
    ".zip": "application/zip",
}
DOC_PAGES = {
    "index.html",
    "guide.js",
    "guide.css",
    "openapi.json",
    "service-openapi.json",
    "api-docs.zip",
}
DOCS = {"/api-docs/" + f for f in DOC_PAGES} | {
    "/guide/" + f
    for f in DOC_PAGES
    | {
        "catalog.html",
        "discovery.html",
        "integration.html",
        "ask-focus.html",
        "api.html",
        "handoff.html",
        "cutover.html",
        "connect.html",
        "catalog.csv",
        "mapping.csv",
        "catalog.json",
        "guide-site.zip",
        "kiro-kit.zip",
    }
}
AGENT = dict(
    name="fgi-guide",
    description="Trace synthetic FGI blockers and schedule evidence.",
    input_content_types=["text/plain"],
    output_content_types=["text/plain"],
)
ECONOMICS = {
    "economics": ["scene"],
    "economics/study": ["cohort", "against"],
    "economics/performance": ["scene", *PERFORMANCE_FILTERS],
    "economics/runtime": ["scene"],
    "economics/board": ["scene"],
    "economics/dispatch": ["scene"],
    "economics/job": ["scene", "key"],
    "economics/training": ["scene", "window", "level", "unit"],
    "economics/inspections": ["scene", "level", "unit"],
    "economics/visits": ["scene"],
    "economics/tracker": ["scene", "elapsed", "team", "level", "unit"],
    "economics/forecast": [
        "scene",
        "q",
        "aircraft",
        "status",
        "offset",
        "focus",
        "level",
        "unit",
    ],
}
OUTLOOK = {k.replace("economics", "outlook", 1): v for k, v in ECONOMICS.items()}
OUTLOOK["outlook/parts"] = ["scene", "impact", "offset", "level", "unit"]
OUTLOOK["outlook/decisions"] = list(DECISION_FILTERS)
ECONOMICS.update(OUTLOOK)
BOARDS = ("reference/board", "economics/board", "outlook/board")
PATHS = [
    *ECONOMICS,
    "reference",
    "reference/board",
    "reference/closure",
    "snapshot",
    "calendar",
    "etracs",
    "inspections",
    "inspections/customer",
    "baseline",
    "tracker",
    "closure",
    "jobs",
    "jobs/{id}",
    "dispatch",
    "fleet",
    "customer",
    "shortages",
    "performance",
    "rollup",
    "mechanics",
    "labor",
    "priorities",
    "miss-impact",
    "sources",
    "reviews",
    "events",
    "handoffs",
]


def schema():
    """Versioned input contract for synthetic adapters."""
    params = {
        **ECONOMICS,
        "reference": ["scene", "status", "q", "offset", "sample"],
        "reference/board": ["scene", "sample"],
        "reference/closure": ["scene", "sample"],
        "tracker": ["elapsed", "level", "unit"],
        "inspections": ["elapsed"],
        "calendar": ["at"],
        "closure": ["plan_id", "level", "unit"],
        "rollup": [
            "period",
            "date",
            "start",
            "end",
            "duty",
            "plan_id",
            "level",
            "unit",
            "group",
        ],
        "mechanics": ["bemsid", "soi", "team", "duty", "level", "unit"],
        "labor": ["bemsid", "soi"],
        "priorities": ["level", "unit", "status", "view", "elapsed"],
        "miss-impact": ["level", "unit", "soi"],
        "etracs": ["line_number", "soi", "part_number", "etrac_id", "elapsed"],
        "jobs": [
            "person",
            "aircraft",
            "team",
            "status",
            "soi",
            "line_number",
            "bemsid",
        ],
        "events": ["after"],
    }
    params["dispatch"] = params["jobs"]
    payloads = {
        "ask": [["question"], ["context", "elapsed"]],
        "handoffs": [["revision", "job", "actor", "state", "version"], ["elapsed"]],
        "reviews": [
            ["revision", "actor", "note"],
            [
                "job",
                "kind",
                "related",
                "relation",
                "observed",
                "ticket",
                "version",
                "state",
            ],
        ],
    }
    paths = {}
    for name in PATHS + ["ask"]:
        item = paths["/api/v1/" + name] = {}
        item["parameters"] = [
            {
                "name": "shift",
                "in": "query",
                "schema": {"type": "string", "enum": list(SHIFTS)},
            }
        ]
        if name in ECONOMICS:
            item["parameters"] = []
        if name != "ask":
            get = item["get"] = {
                "responses": {"200": {"description": "Synthetic " + name}}
            }
            if name in BOARDS:
                get["responses"]["200"].update(
                    description="Verified complete lead board from the attached experiment",
                    content={"text/html": {"schema": {"type": "string"}}},
                )
            get["parameters"] = [
                dict(
                    name=k,
                    **{"in": "query"},
                    schema={
                        "type": "integer"
                        if k in ("after", "offset", "elapsed")
                        else "string"
                    },
                )
                for k in params.get(name, ())
            ]
            for param in get["parameters"]:
                key = param["name"]
                if name in ECONOMICS:
                    if key == "window":
                        param["schema"].update(
                            enum=["shift", "day", "week"], default="day"
                        )
                        param["description"] = (
                            "Include the next 1, 3 or 21 shifts starting with the selected cutoff. Each option keeps the booked time."
                        )
                    if key == "cohort":
                        from fleet_study_view import COHORTS

                        param["schema"].update(enum=list(COHORTS), default="all")
                        param["description"] = (
                            "Filter matched streams. Unseen covers only workloads withheld from development in the current comparison."
                        )
                    if key == "against":
                        param["schema"].update(
                            enum=list(fleet_release.METHODS), default="baseline"
                        )
                        param["description"] = (
                            "Reference for cost changes. Filtering cannot change the selected method."
                        )
                    if key == "scene":
                        param["schema"].update(
                            enum=list(fleet_release.SCENES),
                            default="recovery"
                            if name.endswith("/runtime")
                            else "busy"
                            if name in OUTLOOK
                            else "removal",
                        )
                    if key == "opening":
                        param["schema"].update(enum=list(fleet_release.SCENES[:-1]))
                        param["description"] = (
                            "For a single shift, choose a frozen plan closed by the selected cutoff. Defaults to the latest closed plan."
                        )
                    if key == "key":
                        param["required"] = True
                        param["schema"].update(minLength=1, maxLength=150)
                        param["description"] = (
                            "Use the job key from this cutoff. A repeating inspection SOI alone is ambiguous."
                        )
                    if key == "impact":
                        param["schema"].update(minLength=1)
                        param["description"] = (
                            "Exact impact ID from this cutoff. Returns a paged trace of linked SOIs and their additional restrictions."
                        )
                    if key == "team":
                        param["description"] = (
                            "Exact frozen team. Alternatively use level and unit for a single reporting filter. Omit all filters for FGI."
                        )
                    if key == "status":
                        param["schema"].update(
                            enum=["Committed", "Blocked", "Forecast"]
                            + (["Conditional"] if name in OUTLOOK else [])
                        )
                    if key == "offset":
                        param["schema"].update(minimum=0)
                    if key == "focus":
                        param["schema"].update(enum=list(fleet_release.FOCUS))
                        param["description"] = (
                            "Filter committed SOIs by protected status, slack or verified development opportunity. Can only be combined with the Committed status."
                        )
                    if key == "q":
                        param["schema"].update(
                            maxLength=80 if name == "outlook/decisions" else 150
                        )
                    if key == "panel":
                        param["schema"].update(enum=list(PANELS), default="overview")
                        param["description"] = (
                            "Read opening economics and as-of observations separately. Impact and interventions support search and 20-row pages."
                        )
                    if key == "filter":
                        from interventions import ORDER
                        from decision_data import IMPACTS

                        param["schema"].update(enum=[*ORDER, *IMPACTS])
                        param["description"] = (
                            "Use an action tier for interventions or a scenario kind for impact. Omit for all."
                        )
                if key == "sample":
                    param["schema"].update(
                        enum=["current", "control", "inspections"], default="control"
                    )
                if name == "calendar" and key == "at":
                    param["schema"] = contracts.instant
                if name == "labor":
                    param["required"] = True
                if key == "level" and name in (
                    "outlook/forecast",
                    "economics/forecast",
                    "outlook/parts",
                    "outlook/decisions",
                ):
                    param["description"] = (
                        "Select one opening organization before pagination. Supply unit with team, mbu or superintendent. The scope object counts its whole workload before search. Aircraft prices and material history cover the full plan."
                    )
                if key in ("level", "group"):
                    param["schema"]["enum"] = (["fgi"] if key == "level" else []) + [
                        "team",
                        "superintendent",
                        "mbu",
                    ]
                if key == "duty":
                    param["schema"]["enum"] = ["1", "2", "3", "all"] + (
                        ["on"] if name == "mechanics" else []
                    )
                if key == "period":
                    param["schema"]["enum"] = ["shift", "day", "range"]
                if key == "view":
                    param["schema"]["enum"] = ["cutoff", "open", "attention"]
                if key in ("date", "start", "end"):
                    param["schema"]["format"] = "date"
                if key == "elapsed":
                    param["schema"].update(
                        minimum=0,
                        maximum=SPAN
                        if name
                        in ("economics/tracker", "outlook/tracker", "outlook/decisions")
                        else SPAN - 1,
                        **(
                            {}
                            if name == "priorities"
                            else {
                                "default": 360
                                if name
                                in (
                                    "tracker",
                                    "economics/tracker",
                                    "outlook/tracker",
                                    "outlook/decisions",
                                )
                                else 0
                            }
                        ),
                    )
            if "{id}" in name:
                get["parameters"].append(
                    {
                        "in": "path",
                        "name": "id",
                        "required": True,
                        "schema": {"type": "string"},
                    }
                )
        if name in payloads:
            required, extra = payloads[name]
            body = {
                "type": "object",
                "required": required,
                "properties": {
                    k: {
                        "type": "integer"
                        if k in ("ticket", "version", "observed", "elapsed")
                        else "string"
                    }
                    for k in required + extra
                },
            }
            if "elapsed" in extra:
                body["properties"]["elapsed"].update(minimum=0, maximum=SPAN - 1)
            if name == "reviews":
                body["oneOf"] = [
                    {"required": ["job", "kind"]},
                    {"required": ["ticket", "version", "state"]},
                ]
                body["properties"]["kind"]["enum"] = sorted(ROUTES)
            item["post"] = {
                "responses": {
                    "200": {"description": "Reply"},
                    "400": {"description": "Invalid input"},
                    "409": {"description": "Stale revision"},
                },
                "requestBody": {
                    "required": True,
                    "content": {"application/json": {"schema": body}},
                },
            }
    paths["/api/v1/blocker-review"] = contracts.review_endpoint(
        paths["/api/v1/economics/performance"]["get"]["parameters"]
    )
    contracts.describe(paths)
    return {
        "openapi": "3.1.0",
        "info": {"title": "Synthetic FGI", "version": "1.4.0"},
        "components": {"schemas": contracts.shapes()},
        "paths": paths,
    }


class App:
    def __init__(self, path, reference=None, shift="day", clocks=None):
        self.reference = (
            reference
            if isinstance(reference, ReferenceView)
            else ReferenceView(reference)
        )
        self.path = path
        self._lock = Lock()
        self._views = {shift: self}
        self.archive = Archive(path)
        self._clocks = tuple(workforce.clocks()) if clocks is None else tuple(clocks)
        self.data = snapshot(shift=shift, archive=self.archive, clocks=self._clocks)
        self.frozen = self.archive.baselines[-1]
        self.net = Network(self.data, self._clocks)
        self.log = Log(path, self.data)

    def view(self, name):
        if name not in SHIFTS:
            raise ValueError("Unknown shift")
        with self._lock:
            if name not in self._views:
                self._views[name] = App(self.path, self.reference, name, self._clocks)
            return self._views[name]

    def read(self, path, q):
        if path == "/api/v1/blocker-review":
            from fleet_claims import scores

            return scores(q, self.path)
        if path.removeprefix("/api/v1/") in ECONOMICS and path.startswith("/api/v1/"):
            if path[8:] in OUTLOOK:
                import forward_release

                return forward_release.get(path[8:], q)
            return fleet_release.get(path[8:], q)
        if "shift" in q and q["shift"] != self.data["shift"]:
            return self.view(q["shift"]).read(path, q)
        d = self.data
        if path == "/openapi.json":
            return schema()
        if path == "/ping":
            return {}
        if path == "/agents":
            return {"agents": [AGENT]}
        if path == "/agents/fgi-guide":
            return AGENT
        if path == "/health":
            return {"revision": d["revision"], "synthetic": True}
        if not path.startswith("/api/v1/"):
            raise KeyError
        name = path[8:]
        if name in ("reference", "reference/board", "reference/closure"):
            sample = self.reference.select(q.get("sample", "control"))
            if name == "reference":
                return sample.page(q) | {"primary_attached": bool(self.reference.home)}
            if name == "reference/board":
                return sample.board(q.get("scene", "initial"))
            return sample.closure(q.get("scene"))
        if name == "inspections/customer":
            if set(q) - {"shift"}:
                raise ValueError("Customer outlook uses the published cutoff")
            return inspection_view.outlook(d["shift"])
        if name == "inspections":
            if set(q) - {"shift", "elapsed"}:
                raise ValueError("Choose a shift and inspection observation time")
            elapsed = q.get("elapsed", 0)
            if isinstance(elapsed, str) and elapsed.isascii() and elapsed.isdecimal():
                elapsed = int(elapsed)
            return inspection_view.view(d["shift"], elapsed)
        if name == "baseline":
            return d["frozen"]
        if name == "closure":
            return selected_close(
                d, self.archive.closure(q.get("plan_id", d["last_close"]["plan_id"])), q
            )
        if name == "rollup":
            return rollup(d, q)
        if name == "calendar":
            at = q.get("at", d["cutoff"])
            if not isinstance(at, str) or "T" not in at:
                raise ValueError("Use an offset-aware ISO timestamp")
            return describe(datetime.fromisoformat(at), d["zone"])
        if name == "mechanics":
            return mechanic_records(d, q)
        if name == "labor":
            people = {m["bemsid"] for m in d["mechanics"]}
            if (
                q.get("bemsid") not in people
                or q.get("soi") not in self.net.jobs.keys() | d["completed"].keys()
            ):
                raise ValueError("Choose a synthetic BEMSID and SOI in this revision")
            clocks = workforce.posted(
                self.frozen.source.at,
                q["bemsid"],
                q["soi"],
                people,
                etrac.demo_index(),
                self._clocks,
            )
            return dict(
                revision=d["revision"],
                cutoff=d["cutoff"],
                items=clocks,
                touches=len(clocks),
                labor_revision=self.frozen.labor,
            )
        if name == "miss-impact":
            return self.net.misses(q)
        if name == "priorities" and "elapsed" not in q:
            return priority_records(d, q)
        if name in ("etracs", "tracker", "priorities"):
            raw = q.get("elapsed", "360" if name == "tracker" else "0")
            if isinstance(raw, str) and raw.isascii() and raw.isdecimal():
                raw = int(raw)
            if name in ("tracker", "priorities"):
                progress = observe(d, self.frozen, raw, self.log.handoffs())
                return (
                    scoped_progress(d, progress, q)
                    if name == "tracker"
                    else priority_records(d, q, progress)
                )
            if type(raw) is not int or not 0 <= raw < SPAN:
                raise ValueError("Outside shift")
            t = observe(d, self.frozen, raw) if raw else None
            return dict(
                revision=d["revision"],
                plan_id=self.frozen.id,
                cutoff=d["cutoff"],
                asof=t["asof"] if t else d["cutoff"],
                provisional=bool(raw),
                items=[
                    r
                    for r in (t["materials"] if t else d["etracs"])
                    if all(
                        r[k] == q[k]
                        for k in ("line_number", "soi", "part_number", "etrac_id")
                        if k in q
                    )
                ],
            )
        if name == "customer":
            return customer(d)
        if name == "snapshot":
            return {
                **d,
                "routes": ROUTES,
                "review_recipients": RECIPIENTS,
                "steps": {k: sorted(v) for k, v in TRANSITIONS.items()},
            }
        if name.startswith("jobs/"):
            return self.net.trace(name[5:])
        if name == "handoffs":
            return self.log.handoffs()
        if name == "reviews":
            return self.log.tickets()
        if name == "events":
            cursor = int(q.get("after", "0"))
            if not 0 <= cursor < 2**63:
                raise ValueError("Invalid event cursor")
            return self.log.events(cursor)
        if name == "sources":
            return contracts.catalog(d)
        if name == "performance":
            return {
                k: d[k] for k in ("trend", "history", "teams", "revision", "last_close")
            }
        if name in ("jobs", "dispatch"):
            records = [
                j
                for j in d["jobs"]
                if (name == "jobs" or j["status"] == "This shift")
                and all(
                    j[k] == q[k]
                    for k in ["team", "aircraft", "status", "soi", "line_number"]
                    if k in q
                )
                and ("person" not in q or q["person"] in j["crew"])
                and ("bemsid" not in q or q["bemsid"] in j["bemsids"])
            ]
        elif name == "fleet":
            records = d["fleet"]
        elif name == "shortages":
            records = d["parts"]
        else:
            raise KeyError
        return dict(
            revision=d["revision"],
            cutoff=d["cutoff"],
            items=records,
            plan_id=self.frozen.id,
            credit_date=d["frozen"]["credit_date"],
            shift_number=d["frozen"]["shift_number"],
        )

    def write(self, path, p):
        if path == "/api/v1/blocker-review":
            from fleet_claims import serve as review

            return review(p, self.path)
        if path == "/api/v1/ask":
            progress = (
                observe(self.data, self.frozen, p["elapsed"])
                if "elapsed" in p
                else None
            )
            return self.net.ask(
                p.get("question"), p.get("context", ""), progress=progress
            )
        if path == "/api/v1/handoffs":
            return self.log.handoff(p)
        if path == "/api/v1/reviews":
            return self.log.append(p)
        if path == "/runs":
            if p.get("agent_name") != AGENT["name"] or p.get("mode", "sync") != "sync":
                raise ValueError("Only synchronous fgi-guide runs supported")
            if p.get("session") or p.get("session_id"):
                raise ValueError("Sessions are not available")
            try:
                msg = p["input"][-1]
                part = msg["parts"][0]
                if (
                    len(msg["parts"]) != 1
                    or msg.get("role", "user") != "user"
                    or part.get("content_type", "text/plain") != "text/plain"
                    or part.get("content_encoding", "plain") != "plain"
                ):
                    raise ValueError("One plain text part required")
                text = part["content"]
            except (AttributeError, TypeError, IndexError, KeyError):
                raise ValueError("Missing message text")
            result = self.net.ask(text)
            content = (
                result["answer"]
                + "\nEvidence: "
                + result["source"]
                + " @ "
                + result["revision"]
                + " "
                + " ".join(result["links"])
                + (
                    (
                        "\nDecision study "
                        + result["decision_revision"]
                        + " · forecast "
                        + result["forecast_revision"]
                        + " · as of "
                        + result["asof"]
                    )
                    if result.get("decision_revision")
                    else ""
                )
            )
            return dict(
                run_id=str(uuid4()),
                agent_name=AGENT["name"],
                status="completed",
                output=[
                    dict(
                        role="agent/fgi-guide",
                        parts=[dict(content_type="text/plain", content=content)],
                    )
                ],
            )
        raise KeyError


def query_fields(query):
    """Do not let duplicate or empty date and shift inputs silently select another cut."""
    fields = parse_qs(query, keep_blank_values=True, max_num_fields=64)
    if any(len(values) != 1 for values in fields.values()):
        raise ValueError("Each filter must have one value")
    if any(
        values[0] == "" and key not in ("unit", "status", "q")
        for key, values in fields.items()
    ):
        raise ValueError("A filter is missing its value")
    return {key: values[0] for key, values in fields.items()}


class Handler(BaseHTTPRequestHandler):
    def application(self):
        return self.server.app

    def walkthrough(self, path):
        # These files are static even on a nested Connect mount. No snapshot,
        # planner, identity, review journal or other application data is read.
        source = WEB / path[1:]
        mime = WALKTHROUGH[path]
        length = source.stat().st_size
        start, stop, status = 0, length, 200
        partial = None
        if (
            mime == "video/mp4"
            and self.command == "GET"
            and "Range" in self.headers
            and "If-Range" not in self.headers
        ):
            interval = video_range(self.headers["Range"], length)
            if interval:
                start, stop = interval
                status = 206
                partial = f"bytes {start}-{stop - 1}/{length}"
            else:
                stop, status = 0, 416
                partial = f"bytes */{length}"
        self.send_response(status)
        if mime.startswith("text/"):
            mime += "; charset=utf-8"
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(stop - start))
        if mime == "video/mp4":
            self.send_header("Accept-Ranges", "bytes")
        if partial:
            self.send_header("Content-Range", partial)
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        try:
            self.end_headers()
            if self.command == "HEAD" or start == stop:
                return
            self.write_walkthrough(walkthrough_blocks(source, start, stop))
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # A seek can cancel the current download.
            self.close_connection = True

    def write_walkthrough(self, blocks):
        for block in blocks:
            self.wfile.write(block)

    def send(self, value, status=200, ctype="application/json"):
        buf = (
            value
            if isinstance(value, bytes)
            else json.dumps(value, ensure_ascii=False).encode()
        )
        self.send_response(status)
        self.send_header(
            "Content-Type",
            ctype if ctype == "application/zip" else ctype + "; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(buf)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        policy = "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        if ctype == "text/html" and unquote(urlsplit(self.path).path) in (
            "/api/v1/economics/board",
            "/api/v1/outlook/board",
        ):
            script = (WEB / "fleet-board.js").read_text().encode()
            signature = b64encode(sha256(script).digest()).decode("ascii")
            policy += f"; script-src 'sha256-{signature}'"
        self.send_header("Content-Security-Policy", policy)
        try:
            self.end_headers()
            self.wfile.write(buf)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Switching desks can cancel an in-flight read. The client is
            # gone. Never try a second response or replay a submitted report.
            self.close_connection = True
            self.log_error("Client disconnected during response")

    def handle_api(self, post):
        url = urlsplit(self.path)
        path = unquote(url.path)
        try:
            if post:
                if (
                    self.headers.get_content_type() != "application/json"
                    and not (path == "/runs" and "Content-Type" not in self.headers)
                ) or self.headers.get("Sec-Fetch-Site") == "cross-site":
                    return self.send({"error": "Same-origin JSON required"}, 403)
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 < n <= 16384:
                    raise ValueError("Invalid request length")
                data = json.loads(self.rfile.read(n))
                if not isinstance(data, dict):
                    raise ValueError("Expected object")
                shift = query_fields(url.query).get("shift", "day")
                return self.send(self.application().view(shift).write(path, data))
            if path == "/favicon.ico":
                return self.send(b"", 204, "image/x-icon")
            if path in ("/guide", "/api-docs"):
                self.send_response(302)
                self.send_header("Location", path[1:] + "/index.html")
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path in ("/guide/", "/api-docs/"):
                path += "index.html"
            if path in DOCS:
                doc = WEB / path[1:]
                return self.send(doc.read_bytes(), 200, DOC_MIME[doc.suffix])
            if path in WALKTHROUGH:
                return self.walkthrough(path)
            if path == "/customer":
                path = "/"
            if path == "/analytics":
                path = "/analytics.html"
            if path in (
                "/",
                "/app.js",
                "/preview.js",
                "/style.css",
                "/icons.js",
                "/management.js",
                "/inspections.js",
                "/fleet-results.js",
                "/fleet-inspections.js",
                "/fleet-inspections.css",
                "/visits.html",
                "/visits.js",
                "/fleet-training.js",
                "/fleet-training.css",
                "/fleet-reviews.js",
                "/fleet-reviews.css",
                "/fleet-results.css",
                "/fleet-follow.js",
                "/fleet-study.js",
                "/economics.js",
                "/command.js",
                "/command.css",
                "/economics.css",
                "/outlook.js",
                "/roles.css",
                "/roles.js",
                "/shift-practice.js",
                "/outlook.css",
                "/analytics.html",
                "/analytics.css",
                "/analytics.js",
            ):
                f = WEB / (path[1:] or "index.html")
                return self.send(
                    f.read_bytes(),
                    200,
                    {
                        ".html": "text/html",
                        ".css": "text/css",
                        ".js": "text/javascript",
                    }[f.suffix],
                )
            result = self.application().read(path, query_fields(url.query))
            return self.send(
                result,
                ctype="text/html" if path[8:] in BOARDS else "application/json",
            )
        except Conflict as e:
            self.send({"error": str(e)}, 409)
        except KeyError:
            self.send({"error": "Not found"}, 404)
        except ValueError as e:
            self.send({"error": str(e)}, 400)
        except fleet_release.ArtifactError:
            self.send({"error": fleet_release.UNVERIFIED}, 503)
        except FileNotFoundError:
            self.send({"error": "Source files unavailable"}, 503)

    def do_GET(self):
        self.handle_api(False)

    def do_HEAD(self):
        if unquote(urlsplit(self.path).path) in WALKTHROUGH:
            self.handle_api(False)
        else:
            self.send_error(501)

    def do_POST(self):
        self.handle_api(True)


def serve(host, port, path, reference=None, *, inspection_reference=None):
    server = ThreadingHTTPServer((host, port), Handler)
    server.app = App(
        path,
        ReferenceView(reference, inspection_reference)
        if inspection_reference
        else reference,
    )
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=3000, type=int)
    parser.add_argument("--db", default="results/roster-workspace.sqlite3")
    parser.add_argument("--reference", type=Path, help="Matched 50k run directory")
    parser.add_argument(
        "--inspection-reference",
        type=Path,
        help="Verified 50k inspection run directory",
    )
    args = parser.parse_args()
    Path(args.db).parent.mkdir(exist_ok=True, parents=True)
    serve(
        args.host,
        args.port,
        args.db,
        args.reference,
        inspection_reference=args.inspection_reference,
    ).serve_forever()
