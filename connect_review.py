"""Synthetic, stateless WSGI entry point for a Posit Connect rehearsal.

No production identity, scheduler launch, database driver or durable write path.
Use the actual normalized API and board validation rather than a second mock.
"""

import argparse
from email.message import Message
from http import HTTPStatus
from io import BytesIO
from pathlib import Path
import re
from socketserver import ThreadingMixIn
from urllib.parse import quote
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from hosted import Review, snapshot
from workspace import Handler


def bundle_release():
    """Only the offline packager supplies a pinned source revision."""
    path = Path(__file__).with_name("review-commit.txt")
    if not path.is_file() or path.is_symlink():
        return None
    marker = path.read_bytes()
    if not re.fullmatch(rb"[0-9a-f]{40}\n", marker):
        raise ValueError("Invalid staged commit")
    return "connect-bundle/" + marker[:40].decode("ascii")


BUNDLE_RELEASE = bundle_release()


class Request(Handler):
    """Adapt one WSGI request to the shared local API and security headers.

    Avoid running a socket server at import time. SCRIPT_NAME is the mount and
    PATH_INFO has already been decoded by the WSGI gateway. No routing, access
    decisions or links depend on caller-controlled forwarding headers.
    """

    def __init__(self, env):
        self.command = env["REQUEST_METHOD"]
        self.headers = Message()
        for incoming, header in (
            ("CONTENT_TYPE", "Content-Type"),
            ("CONTENT_LENGTH", "Content-Length"),
            ("HTTP_SEC_FETCH_SITE", "Sec-Fetch-Site"),
            ("HTTP_RANGE", "Range"),
            ("HTTP_IF_RANGE", "If-Range"),
        ):
            if env.get(incoming):
                self.headers[header] = env[incoming]
        self.rfile = env["wsgi.input"]
        self.wfile = BytesIO()
        self.stream = None
        self.response_headers = []
        self.code = None
        self.path = ""

    def write_walkthrough(self, blocks):
        self.stream = blocks

    def application(self):
        return Review(snapshot())

    def send_response(self, code, message=None):
        if self.code is not None:
            raise RuntimeError("Duplicate HTTP response")
        self.code = HTTPStatus(code)

    def send_header(self, name, value):
        self.response_headers.append((name, str(value)))

    def end_headers(self):
        self.send_header("X-FGI-Workspace", "synthetic-tab")
        if BUNDLE_RELEASE:
            self.send_header("X-FGI-Release", BUNDLE_RELEASE)
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")

    def handle(self, env):
        method = env["REQUEST_METHOD"]
        if method not in {"GET", "POST", "HEAD"}:
            self.send_header("Allow", "GET, HEAD, POST")
            return self.send({"error": "Unsupported method"}, 405)
        path = env.get("PATH_INFO", "")
        query = env.get("QUERY_STRING", "")
        if (
            len(path) > 4096
            or len(query) > 8192
            or "\\" in path
            or "\x00" in path
            or any(v in {".", ".."} for v in path.split("/"))
            or "//" in path
        ):
            return self.send({"error": "Invalid content path"}, 400)
        if not path:
            # A bare content mount must have a trailing slash for relative links.
            # Only a path from the WSGI gateway can be used in this redirect.
            prefix = env.get("SCRIPT_NAME", "")
            if not re.fullmatch(r"(?:/[a-zA-Z0-9_-]+)+", prefix):
                return self.send(
                    {"error": "Open the content URL with a trailing slash"}, 400
                )
            self.send_response(308)
            self.send_header(
                "Location",
                prefix + "/" + ("?" + quote(query, safe="&=%+-._") if query else ""),
            )
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        try:
            url = path.encode("latin-1").decode("utf-8")
            self.path = quote(url, safe="/-._") + ("?" + query if query else "")
            self.handle_api(method == "POST")
        except (UnicodeError, TypeError, ValueError, OverflowError, RecursionError):
            if self.code is not None:
                raise
            self.send({"error": "Invalid review request"}, 400)


def app(environ, start_response):
    request = Request(environ)
    request.handle(environ)
    status = request.code
    start_response(f"{status.value} {status.phrase}", request.response_headers)
    if request.stream is not None:
        return request.stream
    return [] if environ["REQUEST_METHOD"] == "HEAD" else [request.wfile.getvalue()]


def mounted(prefix):
    """Reproduce the content URL boundary locally. The host mounts app itself."""
    if not re.fullmatch(r"(?:/[a-zA-Z0-9_-]+)+", prefix):
        raise ValueError("Use a simple absolute prefix without a trailing slash")

    def simulate(env, start):
        path = env["PATH_INFO"]
        if path != prefix and not path.startswith(prefix + "/"):
            start(
                "404 Not Found",
                [("Content-Type", "text/plain"), ("Content-Length", "0")],
            )
            return []
        return app(dict(env, SCRIPT_NAME=prefix, PATH_INFO=path[len(prefix) :]), start)

    return simulate


class LocalServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def serve(port=3081, prefix="/content/demo-fgi"):
    return make_server(
        "127.0.0.1",
        port,
        mounted(prefix),
        server_class=LocalServer,
        handler_class=Quiet,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--prefix", default="/content/demo-fgi")
    cli.add_argument("--port", type=int, default=3081)
    args = cli.parse_args()
    with serve(args.port, args.prefix) as server:
        print(
            f"Synthetic review at http://127.0.0.1:{server.server_port}{args.prefix}/",
            flush=True,
        )
        server.serve_forever()
