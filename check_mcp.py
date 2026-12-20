"""Optional integration test against the official Python MCP client."""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check():
    config = StdioServerParameters(
        command=sys.executable, args=[str(Path(__file__).with_name("agent_stdio.py"))]
    )
    async with stdio_client(config) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = (await client.list_tools()).tools
        assert len(tools) == 3 and all(t.annotations.readOnlyHint for t in tools)
        resources = (await client.list_resources()).resources
        assert len(resources) == 2
        reply = await client.call_tool("trace_job", {"job_id": "WO-4111"})
        assert not reply.isError and "PK-108" in reply.content[0].text
        evidence = await client.read_resource("fgi://snapshot/sources")
        revision = json.loads(evidence.contents[0].text)["revision"]
        for tool, args in [
            ("lead_assignments", {"aircraft": "AC-201"}),
            ("ask_focus", {"question": "late parts"}),
        ]:
            result = await client.call_tool(tool, args)
            assert not result.isError and revision in result.content[0].text
        print("MCP stdio • 3 tools, 2 resources •", revision)


if __name__ == "__main__":
    asyncio.run(check())
