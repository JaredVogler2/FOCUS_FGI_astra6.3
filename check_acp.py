"""Optional Agent Communication Protocol client acceptance check."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from acp_sdk.client import Client

from workspace import serve


async def check():
    with (
        TemporaryDirectory() as tmp,
        serve("127.0.0.1", 0, Path(tmp) / "acp.db") as server,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            async with Client(
                base_url=f"http://127.0.0.1:{server.server_port}",
                trust_env=False,
                timeout=10,
            ) as client:
                await client.ping()
                agents = [a async for a in client.agents()]
                assert len(agents) == 1
                name = agents[0].name
                assert (await client.agent(name=name)).name == "fgi-guide"
                run = await client.run_sync("Why is WO-4111 blocked?", agent=name)
                run.raise_for_status()
                text = run.output[0].parts[0].content
                assert "PK-108" in text and server.app.data["revision"] in text
                print("ACP discovery + sync run", text)
        finally:
            server.shutdown()


if __name__ == "__main__":
    asyncio.run(check())
