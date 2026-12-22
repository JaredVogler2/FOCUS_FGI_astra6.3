"""End-to-end private synthetic rehearsal. Requires the optional MCP and ACP SDKs."""

import asyncio
from contextlib import contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter
from wsgiref.simple_server import make_server, WSGIRequestHandler

from acp_sdk.client import Client
from acp_sdk.models.errors import ACPError
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from etrac import minute
from forward_release import replay
from service_lab.access import Grant
from service_lab.http import Application
from service_lab.ledger import Ledger
from service_lab.manifest import checkpoints
from service_lab.service import Service
from service_lab.worker import promote, withdraw


class Quiet(WSGIRequestHandler):
    def log_message(self, format, *args):
        pass


@contextmanager
def host(service):
    """The fixture simulates an authenticated read-only principal on loopback."""
    app = Application(service)

    def gateway(env, respond):
        env["REMOTE_USER"] = "fixture-agent"
        return app(env, respond)

    with make_server("127.0.0.1", 0, gateway, handler_class=Quiet) as server:
        runner = Thread(target=server.serve_forever, daemon=True)
        runner.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            runner.join()


def http(port, path, expect=200):
    client = HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        client.request("GET", path, headers={"Remote-User": "simulated-manager"})
        response = client.getresponse()
        assert response.status == expect, (path, response.status)
        assert response.getheader("Cache-Control") == "private, no-store"
        return json.loads(response.read())
    finally:
        client.close()


async def check_agents(port, store, model, at):
    identity = http(port, "/api/v1/status")
    assert identity["status"] == "current" and identity["publication"] == 1
    assert identity["data"]["source"] == checkpoints(model, "busy")
    board = http(port, "/api/v1/outlook/dispatch")
    assert len(board["data"]["assignments"]) == 390
    assert "bemsids" not in json.dumps(board) and not board["data"]["personnel"]
    assert http(port, "/api/v1/reasons", 403) == {"error": "forbidden"}
    panel = http(port, "/api/v1/outlook/decisions?panel=interventions")
    assert panel["data"]["selection"]["counts"]["act"] == 5
    question = "Job impact for SIM-LONG"
    config = StdioServerParameters(
        command=sys.executable,
        args=[
            "-B",
            "-m",
            "service_lab.mcp_server",
            str(store.path),
            "--synthetic-at",
            str(at),
        ],
    )
    async with stdio_client(config) as streams, ClientSession(*streams) as mcp:
        await mcp.initialize()
        tools = (await mcp.list_tools()).tools
        assert {t.name for t in tools} == {
            "fgi_status",
            "fgi_dispatch",
            "fgi_changes",
            "fgi_decisions",
            "fgi_guide",
        }
        assert all(
            t.annotations.readOnlyHint and not t.annotations.destructiveHint
            for t in tools
        )
        assert all(
            not set(t.inputSchema["properties"])
            & {"subject", "role", "scene", "elapsed", "clock", "plan_id"}
            for t in tools
        )
        live = json.loads(
            (await mcp.read_resource("fgi://release/current")).contents[0].text
        )
        assert live["plan_id"] == identity["plan_id"] and live["publication"] == 1

        async def tool(name, **arguments):
            response = await mcp.call_tool("fgi_" + name, arguments)
            assert not response.isError, response.content
            value = response.structuredContent
            assert all(
                value[k] == identity[k]
                for k in (
                    "contract",
                    "publication",
                    "plan_id",
                    "revision",
                    "forecast_revision",
                    "asof",
                    "status",
                )
            )
            assert "bemsids" not in json.dumps(value)
            return value["data"]

        assert await tool("status") == identity["data"]
        assert (
            await tool("dispatch", aircraft="A14")
            == http(port, "/api/v1/outlook/dispatch?aircraft=A14")["data"]
        )
        assert await tool("decisions", panel="interventions") == panel["data"]
        changes = await tool("changes")
        assert changes == http(port, "/api/v1/changes")["data"]
        assert changes["items"][0]["topic"] == "plan.published"
        assert (await tool("changes", after=changes["next_cursor"]))["items"] == []
        guide = await tool("guide", question=question)
        assert "+81,600" in guide["answer"]
        assert (
            await mcp.call_tool(
                "fgi_guide", {"question": "Interventions at minute 479"}
            )
        ).isError

        async with Client(
            base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=15
        ) as acp:
            await acp.ping()
            assert [a.name async for a in acp.agents()] == ["fgi-guide"]
            assert (await acp.agent(name="fgi-guide")).name == "fgi-guide"
            run = await acp.run_sync(question, agent="fgi-guide")
            run.raise_for_status()
            try:
                await acp.run_sync("Interventions at minute 479", agent="fgi-guide")
            except ACPError as err:
                assert err.error.message == "choose_current_decision_topic"
            else:
                raise AssertionError("Agent changed the clock")
            message = run.output[0].parts[0].content
            assert all(
                expected in message
                for expected in [
                    guide["answer"],
                    guide["decision_revision"],
                    identity["plan_id"],
                    identity["forecast_revision"],
                    guide["asof"],
                ]
            )
            print(
                "PASS REST, MCP and ACP agree on current plan, scope, study and response",
                flush=True,
            )
        withdraw(store, model, 1, lambda: at)
        assert http(port, "/api/v1/outlook/dispatch", 503) == {
            "error": "dispatch_withdrawn"
        }
        assert (await mcp.call_tool("fgi_dispatch", {"aircraft": "A14"})).isError
        status = await mcp.call_tool("fgi_status", {})
        assert status.structuredContent["status"] == "withdrawn"
        assert status.structuredContent["publication"] == 2


async def check():
    with TemporaryDirectory() as directory:
        store = Ledger(Path(directory) / "rehearsal.db")
        store.initialize()
        model = replay()
        at = minute(model.row("busy")["cutoff"]) + 360

        def now():
            return at

        started = perf_counter()
        mark = checkpoints(model, "busy")
        proof = promote(store, model, "busy", mark, 0, now)
        assert proof["epoch"] == 1 and not proof["reused"]
        service = Service(
            store,
            model,
            {"fixture-agent": Grant("consumer"), "simulated-manager": Grant("manager")},
            now,
        )
        with host(service) as port:
            board = http(port, "/api/v1/outlook/dispatch")
            assert len(board["data"]["assignments"]) == 390
            print(
                f"PASS recheck archived 50k schedule, publish and retrieve 390 assignments in {perf_counter() - started:.3f}s (excludes solve and render)",
                flush=True,
            )
            await check_agents(port, store, model, at)
            again = promote(store, model, "busy", mark, 2, now)
            assert again["epoch"] == 3 and not again["reused"]
            restored = http(port, "/api/v1/outlook/dispatch")
            assert restored["data"] == board["data"] and restored["publication"] == 3
            events = http(port, "/api/v1/changes")["data"]["items"]
            assert [r["topic"] for r in events] == [
                "plan.published",
                "plan.withdrawn",
                "plan.published",
            ]
        with store.session() as db:
            assert store.version(db) == 0
            assert {
                row[0] for row in db.execute("SELECT DISTINCT channel FROM access_log")
            } == {"http", "mcp", "acp", "worker"}
        print(
            "PASS withdrawal, denial across transports, reverified recovery, durable change cursors and audit"
        )


if __name__ == "__main__":
    asyncio.run(check())
