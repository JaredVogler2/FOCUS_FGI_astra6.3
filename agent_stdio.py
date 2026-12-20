"""Optional read-only MCP transport. Install mcp==1.29.0 to run."""

import json

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from knowledge import Network
from operations import customer, snapshot

mcp = FastMCP("FOCUS FGI • synthetic")
network = Network(snapshot())
read = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)


@mcp.tool(annotations=read)
def trace_job(job_id: str) -> dict:
    """Trace a WO identifier to its aircraft, predecessors, shortages and downstream work."""
    return network.trace(job_id.upper())


@mcp.tool(annotations=read)
def ask_focus(question: str, context: str = "") -> dict:
    """Query the synthetic graph. Optionally continue from a prior context ID."""
    return network.ask(question, context)


@mcp.tool(annotations=read)
def lead_assignments(aircraft: str = "", person: str = "") -> dict:
    """Find verified next-shift bookings by aircraft or full crew name."""
    return {
        "revision": network.data["revision"],
        "items": [
            j
            for j in network.data["jobs"]
            if j["status"] == "This shift"
            and (not aircraft or j["aircraft"] == aircraft.upper())
            and (not person or person in j["crew"])
        ],
    }


@mcp.resource("fgi://snapshot/customer", mime_type="application/json")
def outlook() -> str:
    """Customer projection without internal staffing or economics."""
    return json.dumps(customer(network.data))


@mcp.resource("fgi://snapshot/sources", mime_type="application/json")
def authorities() -> str:
    """Revision, simulated cutoff and owners of the evidence."""
    return json.dumps(
        {key: network.data[key] for key in ["cutoff", "revision", "sources"]}
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
