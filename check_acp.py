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
                run = await client.run_sync(
                    "Which SOI is impacted by PN-8108 on line 0201?", agent=name
                )
                run.raise_for_status()
                reply = run.output[0].parts[0].content
                assert all(
                    x in reply
                    for x in (
                        "SOI WO-4101",
                        "Line 0201",
                        "PK-108",
                        "ECD 2031-03-18T14:00",
                    )
                )
                for prompt, expected in [
                    ("Fleet plan busy job impact SIM-LONG", "+81,600 fleet units"),
                    ("Fleet plan busy forecast risk A29", "32% of scenario weight"),
                    ("Fleet plan busy interventions minute 465", "1 act now"),
                    ("Fleet plan late forecast risk", "P90 unknown"),
                    ("Fleet plan busy ECD cap", "2031-01-23 06:00 ET"),
                    ("Fleet plan busy scarce certifications", "no qualified backup"),
                    ("Fleet plan busy valid excuses", "Fulfillment"),
                    (
                        "Fleet plan busy customer inspections A06 CHECK-01",
                        "12 issued, 12 open, 18 reserved",
                    ),
                    (
                        "Fleet replay removal revalidation line 0006 CHECK-01",
                        "12 issued, 7 open, 0 reserved",
                    ),
                    (
                        "Fleet plan busy which jobs depend on the valve?",
                        "A29 · open review",
                    ),
                    ("Fleet plan late SIM-VALVE part", "2031-01-10 00:00 ET"),
                    ("Fleet plan removal part 0029", "Actual arrival"),
                    ("Fleet replay busy total", "Fleet cost is unknown"),
                    ("Fleet replay busy lower bound", "Fleet total unknown"),
                    ("Fleet replay busy performance 2031-01-02", "Score withheld"),
                    ("Fleet replay recovery performance 2031-01-02 shift 3", "1 of 1"),
                    ("Fleet replay late A26", "price clock is unconfirmed"),
                    ("Fleet economics quiet A28", "before its scheduled 744"),
                    (
                        "How many touches does SIM-M004 have on WO-4120?",
                        "6 posted touches",
                    ),
                    ("Which day gets a Sunday 10pm start?", "counts for Monday"),
                    ("Structures score for 2031-03-18", "1 of 3"),
                    (
                        "How many customer inspection tags are expected?",
                        "270 estimates",
                    ),
                ]:
                    run = await client.run_sync(prompt, agent=name)
                    run.raise_for_status()
                    assert expected in run.output[0].parts[0].content
                print("ACP discovery + sync runs", text, reply)
        finally:
            server.shutdown()


if __name__ == "__main__":
    asyncio.run(check())
