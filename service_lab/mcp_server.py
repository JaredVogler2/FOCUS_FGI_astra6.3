"""Optional read-only stdio adapter for the private synthetic rehearsal.

Use build() from a trusted launcher. A tool cannot pick an actor, change a
cutoff, submit an event, publish a shift or open the database by path.
"""

import argparse
import json
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from forward_release import replay

from .access import Grant
from .ledger import Ledger
from .service import Service


def build(service, subject):
    agent = FastMCP("FOCUS FGI • private synthetic rehearsal")
    read = ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, openWorldHint=False
    )

    def call(op, **params):
        return service.request(subject, op, params, channel="mcp")

    @agent.resource("fgi://release/current", mime_type="application/json")
    def current() -> str:
        """Synthetic publication, validity and evidence references."""
        return json.dumps(call("status"))

    @agent.tool(annotations=read, structured_output=True)
    def fgi_status() -> dict[str, Any]:
        """Check current publication and complete-through marks before using a plan."""
        return call("status")

    @agent.tool(annotations=read, structured_output=True)
    def fgi_dispatch(aircraft: str) -> dict[str, Any]:
        """Read verified opening commitments for one aircraft, without personnel."""
        return call("dispatch", aircraft=aircraft)

    @agent.tool(annotations=read, structured_output=True)
    def fgi_changes(after: int = 0) -> dict[str, Any]:
        """Read change references after an exclusive cursor. Deduplicate by id."""
        return call("changes", after=after)

    @agent.tool(annotations=read, structured_output=True)
    def fgi_decisions(
        panel: Literal["overview", "interventions", "impact", "risk"] = "overview",
        aircraft: str = "",
        offset: int = 0,
    ) -> dict[str, Any]:
        """Read a published synthetic panel. Use aircraft outside overview only."""
        return call("decisions", panel=panel, aircraft=aircraft, offset=offset)

    @agent.tool(annotations=read, structured_output=True)
    def fgi_guide(question: str) -> dict[str, Any]:
        """Explain current interventions, job impact, command center or forecast risk."""
        return call("guide", question=question)

    return agent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument(
        "--synthetic-at",
        type=int,
        required=True,
        help="Fixture UTC minute for this test process only",
    )
    args = parser.parse_args()
    subject = "fixture-agent"
    service = Service(
        Ledger(args.database),
        replay(),
        {subject: Grant("consumer")},
        lambda: args.synthetic_at,
    )
    build(service, subject).run(transport="stdio")


if __name__ == "__main__":
    main()
