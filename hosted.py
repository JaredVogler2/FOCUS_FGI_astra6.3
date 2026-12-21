"""Stateless review of the same synthetic FGI evidence on Vercel.

A worker can reuse the immutable synthetic snapshots. Each feedback simulation
replays only the journal supplied by the current tab, in a fresh temporary
database. The hosted interface has no persistent write path or solver job.
"""

from copy import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

from demo_shifts import SHIFTS
from workspace import App, Handler, query_fields, Conflict
from worklog import Log

SIMULATION = "/api/v1/demo-journal"
MUTATIONS = {"reviews", "handoffs"}
READS = MUTATIONS | {"tracker", "events", "priorities", "state"}
PREFIX = "/api/v1/"
LOCK = Lock()
_WORKER = None
_FOLDER = None
LIMIT = 32


def vercel_release():
    """Report the serving deployment's source. Never interpret request metadata."""
    sha = os.environ.get("VERCEL_GIT_COMMIT_SHA", "")
    if os.environ.get("VERCEL") == "1" and re.fullmatch(r"[0-9a-f]{40}", sha):
        # Expose only a known label. Review branch names may be private.
        label = (
            "vercel-main"
            if os.environ.get("VERCEL_GIT_COMMIT_REF") == "main"
            else "vercel"
        )
        return label + "/" + sha
    return None


def snapshot():
    """One immutable set of synthetic facts per warm worker."""
    global _WORKER, _FOLDER
    with LOCK:
        if _WORKER is None:
            _FOLDER = TemporaryDirectory(prefix="synthetic-fgi-")
            _WORKER = App(Path(_FOLDER.name) / "plans.sqlite")
    return _WORKER


def require(ok, message="Invalid demo request"):
    if not ok:
        raise ValueError(message)


def stamp(value):
    require(isinstance(value, str) and 1 <= len(value) <= 40)
    when = datetime.fromisoformat(value)
    require(when.tzinfo is not None)
    return when.astimezone(timezone.utc).isoformat()


def trial(workspace, request):
    """Validate the tab's prior actions and the next action through the real log."""
    require(isinstance(request, dict))
    journal = request.get("journal")
    require(
        isinstance(journal, list) and len(journal) <= LIMIT,
        "Reset the demo journal to start another trial.",
    )
    allowed = {"journal", "shift", "path", "body"}
    require(set(request) <= allowed)
    shift = request.get("shift")
    path = request.get("path")
    require(isinstance(shift, str) and shift in SHIFTS and isinstance(path, str))
    name, _, params = path.partition("?")
    write = "body" in request
    require(name in (MUTATIONS if write else READS) and (not write or not params))
    if write:
        require(len(journal) < LIMIT, "Reset the demo journal to start another trial.")
    with TemporaryDirectory(prefix="fgi-tab-") as tmp:
        db = Path(tmp) / "events.sqlite"

        def current(key, created=None):
            require(isinstance(key, str) and key in SHIFTS)
            view = copy(workspace.view(key))
            view.log = Log(db, view.data, recorded_at=created)
            return view

        def apply(event):
            require(
                isinstance(event, dict)
                and set(event) == {"shift", "path", "body", "created"}
            )
            require(isinstance(event["path"], str) and event["path"] in MUTATIONS)
            require(isinstance(event["body"], dict))
            view = current(event["shift"], stamp(event["created"]))
            return view.write(PREFIX + event["path"], event["body"])

        for event in journal:
            apply(event)
        if write:
            event = dict(
                shift=shift,
                path=name,
                body=request["body"],
                created=datetime.now(timezone.utc).isoformat(),
            )
            result = apply(event)
            # Leave space for a read envelope and a full query on the next round trip.
            require(
                len(json.dumps([*journal, event], ensure_ascii=False).encode())
                <= 13500,
                "Demo journal full. Reset it to start another trial.",
            )
            return dict(value=result, event=event)
        args = query_fields(params)
        require(not (args.keys() & {"shift"}))
        view = current(shift)
        if name == "state":
            require(not params)
            return dict(
                value={
                    table: view.read(PREFIX + table, {})
                    for table in ("reviews", "handoffs")
                }
            )
        return dict(value=view.read(PREFIX + name, args))


class Review:
    def __init__(self, app, shift="day"):
        self.app = app
        self.shift = shift

    def view(self, shift):
        require(isinstance(shift, str) and shift in SHIFTS, "Unknown shift")
        return Review(self.app, shift)

    def read(self, path, params):
        if path == PREFIX + "blocker-review":
            from fleet_claims import scores

            return scores(params)
        return self.app.read(path, params)

    def write(self, path, body):
        if path == SIMULATION:
            return trial(self.app, body)
        if path == PREFIX + "blocker-review":
            from fleet_claims import serve as review

            return review(body)
        if path in {PREFIX + "reviews", PREFIX + "handoffs"}:
            raise Conflict(
                "Hosted feedback is a tab-local simulation. Use the demo interface."
            )
        if path in {PREFIX + "ask", "/runs"}:
            return self.app.view(self.shift).write(path, body)
        raise KeyError(path)


def route(url):
    """Handle both preserved request paths and internal Vercel rewrites."""
    value = urlsplit(url)
    require(not value.netloc and not value.scheme, "Invalid request target")
    args = parse_qsl(value.query, keep_blank_values=True, max_num_fields=48)
    rewritten = [v for k, v in args if k == "__fgi_path"]
    require(len(rewritten) <= 1, "Ambiguous route")
    path = value.path
    if rewritten:
        original = "/" + rewritten[0]
        allowed = original in (
            "/agents",
            "/agents/fgi-guide",
            "/runs",
            "/ping",
            "/openapi.json",
        ) or original.startswith("/api/v1/")
        require(
            allowed
            and path in ("/api/index", "/api/index.py", "/api", "/api/", original),
            "Unexpected route",
        )
        require(
            all(c not in original for c in ("..", "\\", "?", "#", "\x00")),
            "Invalid route",
        )
        path = quote(original, safe="/-._")
    suffix = urlencode([(k, v) for k, v in args if k != "__fgi_path"])
    return path + ("?" + suffix if suffix else "")


class HostedHandler(Handler):
    """The same security headers and content checks as the local workspace."""

    def application(self):
        return Review(snapshot())

    def end_headers(self):
        self.send_header("X-FGI-Workspace", "synthetic-tab")
        release = vercel_release()
        if release:
            self.send_header("X-FGI-Release", release)
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        super().end_headers()

    def log_message(self, fmt, *args):
        # Never log the visitor's trial, question or search terms.
        pass

    def handle_api(self, post):
        try:
            self.path = route(self.path)
            return super().handle_api(post)
        except (TypeError, ValueError, OverflowError, RecursionError):
            self.send({"error": "Invalid demo request"}, 400)
