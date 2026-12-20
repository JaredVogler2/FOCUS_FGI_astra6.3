"""Optional read-only MCP transport. Install mcp==1.29.0 to run."""

import json
from functools import lru_cache
from typing import Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from knowledge import Network
from operations import customer, observe, snapshot
from shift_cycle import Archive

mcp = FastMCP("FOCUS FGI • synthetic")
Shift = Literal["day", "second", "night", "following"]


@lru_cache(maxsize=4)
def model(shift: Shift):
    """Build the same synthetic cuts with an isolated in-memory archive."""
    archive = Archive(":memory:")
    return Network(snapshot(shift=shift, archive=archive)), archive.baselines[-1]


read = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)


@mcp.tool(annotations=read)
def trace_job(job_id: str, shift: Shift = "day") -> dict:
    """Trace a SOI (job ID) to its aircraft, predecessors, shortages and downstream work."""
    return model(shift)[0].trace(job_id.upper())


@mcp.tool(annotations=read)
def ask_focus(
    question: str, context: str = "", shift: Shift = "day", elapsed: int | None = None
) -> dict:
    """Query the synthetic graph. Pass elapsed 0–479 to include intrashift evidence."""
    network, baseline = model(shift)
    view = observe(network.data, baseline, elapsed) if elapsed is not None else None
    return network.ask(question, context, progress=view)


@mcp.tool(annotations=read)
def lead_assignments(
    aircraft: str = "",
    person: str = "",
    shift: Shift = "day",
    soi: str = "",
    line_number: str = "",
) -> dict:
    """Find verified next-shift bookings by aircraft or full crew name."""
    network, baseline = model(shift)
    return {
        "revision": network.data["revision"],
        "plan_id": baseline.id,
        "items": [
            j
            for j in network.data["jobs"]
            if j["status"] == "This shift"
            and (not aircraft or j["aircraft"] == aircraft.upper())
            and (not person or person in j["crew"])
            and (not soi or j["soi"] == soi.upper())
            and (not line_number or j["line_number"] == line_number)
        ],
    }


@mcp.resource("fgi://snapshot/customer", mime_type="application/json")
def outlook() -> str:
    """Customer projection without internal staffing or economics."""
    return json.dumps(customer(model("day")[0].data))


@mcp.resource("fgi://snapshot/sources", mime_type="application/json")
def authorities() -> str:
    """Revision, simulated cutoff and owners of the evidence."""
    return json.dumps(
        {key: model("day")[0].data[key] for key in ["cutoff", "revision", "sources"]}
    )


@mcp.resource("fgi://shift/{shift}/baseline", mime_type="application/json")
def baseline(shift: Shift) -> str:
    """Frozen cutoff assignments, with SOI, line, protected commitments and crew."""
    return json.dumps(model(shift)[0].data["frozen"])


@mcp.resource("fgi://shift/{shift}/closure", mime_type="application/json")
def closure(shift: Shift) -> str:
    """Previous shift outcomes against the selected cutoff, including uncredited work."""
    return json.dumps(model(shift)[0].data["last_close"])


@mcp.resource("fgi://shift/{shift}/tracker/{elapsed}", mime_type="application/json")
def tracker(shift: Shift, elapsed: int) -> str:
    """As-of tracker and ETRAC revision history. Excludes workspace journal entries."""
    network, plan = model(shift)
    return json.dumps(observe(network.data, plan, elapsed))


if __name__ == "__main__":
    mcp.run(transport="stdio")
