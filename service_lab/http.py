"""Opt-in private WSGI adapter, without a listener or built-in login.

REMOTE_USER and the non-header write decision are trusted WSGI fields installed
by authenticated middleware. Browser headers and demo role selectors have no
authority. Mount separately from the public synthetic app.
"""

from http import HTTPStatus
import json
from urllib.parse import parse_qsl
from uuid import uuid4

from .ledger import ensure, Error

GET = {
    "/api/v1/status": "status",
    "/api/v1/changes": "changes",
    "/api/v1/outlook/dispatch": "dispatch",
    "/api/v1/outlook/decisions": "decisions",
    "/api/v1/reasons": "reasons",
    "/api/v1/results": "results",
    "/api/v1/audit": "audit",
    "/ping": "status",
    "/agents": "status",
    "/agents/fgi-guide": "status",
}
POST = {"/api/v1/reasons": "submit", "/runs": "guide"}
AGENT = dict(
    name="fgi-guide",
    description="Read the current synthetic FGI decision evidence. No write tools.",
    input_content_types=["text/plain"],
    output_content_types=["text/plain"],
)
DISCOVERY = {"/ping": {}, "/agents": {"agents": [AGENT]}, "/agents/fgi-guide": AGENT}


def unique(items):
    result = {}
    for key, value in items:
        ensure(key not in result, 400, "duplicate_field")
        result[key] = value
    return result


def nonfinite(_):
    raise Error(400, "invalid_number")


def body(env, acp):
    kind = env.get("CONTENT_TYPE", "").split(";")[0].strip().lower()
    # The ACP client may omit the media type on its plain, read-only sync call.
    # WSGI may supply text/plain as its default for an absent header.
    ensure(
        kind == "application/json" or (acp and kind in ("", "text/plain")),
        415,
        "json_required",
    )
    size = env.get("CONTENT_LENGTH", "")
    ensure(size and size.isascii() and size.isdecimal(), 411, "length_required")
    ensure(len(size) <= 5 and 0 < int(size) <= 8192, 413, "invalid_length")
    raw = env["wsgi.input"].read(int(size))
    ensure(len(raw) == int(size))
    message = json.loads(
        raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=nonfinite
    )
    ensure(isinstance(message, dict))
    return message


def prompt(p):
    ensure(
        p.keys() <= {"agent_name", "mode", "input", "session", "session_id"}
        and p.get("agent_name") == AGENT["name"]
        and p.get("mode", "sync") == "sync"
        and p.get("session") is None
        and p.get("session_id") is None,
        400,
        "only_synchronous_guide",
    )
    items = p.get("input")
    ensure(isinstance(items, list) and len(items) == 1)
    message = items[0]
    ensure(
        isinstance(message, dict)
        and message.keys() <= {"parts", "role", "created_at", "completed_at"}
        and message.get("role", "user") == "user"
    )
    parts = message.get("parts")
    ensure(isinstance(parts, list) and len(parts) == 1)
    part = parts[0]
    ensure(
        isinstance(part, dict)
        and part.keys()
        <= {
            "name",
            "content",
            "content_type",
            "content_encoding",
            "content_url",
            "metadata",
        }
        and part.get("content_type", "text/plain") == "text/plain"
        and part.get("content_encoding", "plain") == "plain"
        and all(part.get(k) is None for k in ("name", "content_url", "metadata"))
        and type(part.get("content")) is str,
        400,
        "one_plain_text_part",
    )
    return {"question": part["content"]}


def reply(result):
    d = result["data"]
    content = (
        d["answer"]
        + f"\nSynthetic publication {result['publication']} · plan {result['plan_id']}"
        f"\nForecast {result['forecast_revision']} · as of {d['asof']}"
        f"\nStudy {d.get('decision_revision', 'unavailable')}"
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


class Application:
    def __init__(self, service):
        self.service = service

    def parse(self, env):
        method = env.get("REQUEST_METHOD")
        path = env.get("PATH_INFO")
        user = env.get("REMOTE_USER")
        acp = path in DISCOVERY or path == "/runs"
        channel = "acp" if acp else "http"
        # Authenticate before parsing a body. All permissions are checked again
        # by the service even for callers that bypass this adapter.
        ensure(user, 401, "authentication_required")
        grant = self.service.grants.get(user)
        ensure(grant, 403, "not_granted")
        ensure(path in GET or path in POST, 404, "unknown_path")
        methods = {"GET": GET, "POST": POST}
        ensure(method in methods and path in methods[method], 405, "unsupported_method")
        op = methods[method][path]
        grant.authorize(op, channel)
        query = env.get("QUERY_STRING", "")
        ensure(len(query) <= 2048 and not env.get("HTTP_TRANSFER_ENCODING"))
        if method == "GET":
            ensure(env.get("CONTENT_LENGTH", "") in ("", "0"))
            params = unique(
                parse_qsl(
                    query,
                    keep_blank_values=True,
                    strict_parsing=True,
                    max_num_fields=8,
                    errors="strict",
                )
            )
        else:
            ensure(not query)
            ensure(
                acp or env.get("fgi.write_authorized") is True,
                403,
                "trusted_write_required",
            )
            params = body(env, acp)
            if acp:
                params = prompt(params)
        return user, op, params, channel, path

    def respond(self, env):
        try:
            user, op, params, channel, path = self.parse(env)
        except (
            ValueError,
            TypeError,
            KeyError,
            RecursionError,
            AttributeError,
            OSError,
        ) as exc:
            fault = exc if isinstance(exc, Error) else Error(400, "invalid_request")
            agent = env.get("PATH_INFO") in DISCOVERY or env.get("PATH_INFO") == "/runs"
            self.service.record_rejection(
                env.get("REMOTE_USER"), fault.status, channel="acp" if agent else "http"
            )
            raise fault from None
        result = self.service.request(
            user,
            op,
            params,
            channel=channel,
            write_authorized=env.get("fgi.write_authorized") is True,
        )
        if path in DISCOVERY:
            return DISCOVERY[path]
        return reply(result) if path == "/runs" else result

    def __call__(self, env, start_response):
        status = 200
        try:
            data = self.respond(env)
        except Error as exc:
            status = exc.status
            data = {"error": exc.code}
            if env.get("PATH_INFO") in DISCOVERY or env.get("PATH_INFO") == "/runs":
                data = {
                    "code": "server_error" if status >= 500 else "invalid_input",
                    "message": exc.code,
                }
        raw = json.dumps(data, allow_nan=False, separators=(",", ":")).encode("utf-8")
        start_response(
            f"{status} {HTTPStatus(status).phrase}",
            [
                ("Content-Type", "application/json; charset=utf-8"),
                ("Cache-Control", "private, no-store"),
                ("X-Content-Type-Options", "nosniff"),
                ("Content-Length", str(len(raw))),
            ],
        )
        return [raw]
