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
        assert {t.name for t in tools} == {
            "lead_assignments",
            "trace_job",
            "ask_focus",
            "mechanic_history",
            "closed_performance",
            "priority_work",
            "customer_inspections",
            "fleet_economics",
            "fleet_plan",
            "planning_dates",
            "fleet_study",
            "fleet_work",
            "fleet_tracker",
            "fleet_decisions",
            "fleet_runtime",
            "fleet_training",
            "fleet_inspections",
            "fleet_performance",
            "fleet_job",
        }
        assert all(
            t.annotations.readOnlyHint and not t.annotations.destructiveHint
            for t in tools
        )
        resources = (await client.list_resources()).resources
        assert len(resources) == 2
        reply = await client.call_tool("trace_job", {"job_id": "WO-4111"})
        assert not reply.isError and "PK-108" in reply.content[0].text
        evidence = await client.read_resource("fgi://snapshot/sources")
        source = json.loads(evidence.contents[0].text)
        revision = source["revision"]
        for tool, args in [
            ("lead_assignments", {"aircraft": "AC-201"}),
            ("ask_focus", {"question": "late parts"}),
        ]:
            result = await client.call_tool(tool, args)
            assert not result.isError and revision in result.content[0].text
        templates = (await client.list_resource_templates()).resourceTemplates
        assert len(templates) == 5

        async def resource(uri):
            return json.loads(
                (await client.read_resource("fgi://shift/" + uri)).contents[0].text
            )

        plan = await resource("day/baseline")
        assert source["plan_id"] == plan["id"]
        assert source["revisions"] == {
            "labor": plan["labor_revision"],
            "materials": plan["material_revision"],
            "opening": plan["source"],
        }
        assert source["credit_date"] == plan["credit_date"]
        assert source["shift_number"] == plan["shift_number"]
        tracker = await resource("day/tracker/360")
        close = await resource("second/closure")
        assert tracker["plan_id"] == close["plan_id"] == plan["id"]
        assert (
            tracker["summary"]["confirmed"] == 31
            and close["earned"] == 45
            and close["score"] == 86
        )
        result = await client.call_tool(
            "ask_focus", dict(question="PN-8613", elapsed=360)
        )
        assert not result.isError and "SOI WO-4186" in result.content[0].text
        result = await client.call_tool(
            "lead_assignments", dict(soi="WO-4101", line_number="0201", shift="second")
        )
        assert not result.isError and "WO-4101" in result.content[0].text

        async def tool(name, **params):
            result = await client.call_tool(name, params)
            assert not result.isError
            assert isinstance(result.structuredContent, dict)
            return result.structuredContent

        study = await tool("fleet_study", cohort="unseen", against="search")
        assert len(study["cases"]) == 14 and study["against"] == "search"
        partial = [r for r in study["cases"] if r["scene"] == "busy"]
        assert len(partial) == 2 and all(
            r["total_change"] is None and r["partial_change"] is not None
            for r in partial
        )
        assert study["bounds"]["full"] == 10 and study["bounds"]["partial"] == 4
        assert all(r["quality"]["captured_bp"] is None for r in partial)
        ecd = await tool(
            "fleet_study", timeline="outlook", cohort="unseen", against="search"
        )
        assert ecd["timeline"] == "outlook" and study["timeline"] == "control"
        assert ecd["revision"] != study["revision"]
        assert len(ecd["cases"]) == 4 and ecd["bounds"]["full"] == 2
        assert all(
            r["placed"] == r["open"] and not r["unknown_finish"] for r in ecd["cases"]
        )
        assert all(
            r["unknown_price"] == ["A26"] and r["total_change"] is None
            for r in ecd["cases"]
            if r["scene"] == "late"
        )
        assert all(r["initial_max"] is None for r in ecd["methods"])
        econ = await tool("fleet_economics", scene="busy")
        assert econ["penalty"] is None and econ["priced"] == 28
        pins = await tool("fleet_work", scene="busy", focus="protected")
        assert pins["total"] == econ["protected"]
        assert all(x["preference"]["protected"] for x in pins["items"])
        blocked = await tool("fleet_work", scene="busy", status="Blocked", q="A13-0141")
        assert blocked["total"] == 1 and blocked["items"][0]["reason"] == "parts"
        frozen = json.loads(
            (await client.read_resource("fgi://fleet/busy/dispatch")).contents[0].text
        )
        assert econ["plan_id"] == frozen["id"] == blocked["plan_id"]
        link = await tool("fleet_job", scene="busy", key="A13-0141")
        assert link["plan_id"] == frozen["id"] and link["node"]["state"] == "Blocked"
        assert any(
            x["part"] == "SIM-IMPACT" and not x["received"] for x in link["parts"]
        )
        initial = await tool("fleet_performance", scene="initial")
        assert initial["results"] is None and initial["closed_through"] is None
        incomplete = await tool(
            "fleet_performance", scene="busy", period="day", date="2031-01-02"
        )
        assert incomplete["results"]["score"] is None
        assert incomplete["results"]["coverage"] == {
            "expected": 3,
            "closed": 1,
            "complete": False,
        }
        scores = await tool(
            "fleet_performance",
            scene="recovery",
            period="day",
            date="2031-01-02",
            group="superintendent",
        )
        assert scores["closed_through"] == "fallback"
        assert scores["results"]["score"] is not None
        assert scores["results"]["coverage"] == {
            "expected": 3,
            "closed": 3,
            "complete": True,
        }
        assert len(scores["results"]["groups"]) == 3
        observed = await tool("fleet_tracker", scene="busy", elapsed=360)
        assert observed["plan_id"] == frozen["id"] and observed["score"] is None
        assert len(observed["items"]) == len(frozen["assignments"])
        answer = await tool("ask_focus", question="Fleet economics busy coverage")
        assert (
            answer["plan_id"] == econ["plan_id"]
            and "28 have prices" in answer["answer"]
        )
        forward = await tool("fleet_plan", scene="busy")
        command = await tool("fleet_decisions", scene="busy", panel="overview")
        guide = await tool(
            "ask_focus", question="Fleet plan busy interventions minute 360"
        )
        assert guide["decision_revision"] == command["study"]["revision"]
        assert guide["asof"] == command["asof"] and "5 act now" in guide["answer"]
        assert (
            command["plan_id"] == forward["plan_id"]
            and command["selection"]["commitments"] == 390
        )
        assert (
            command["study"]["available"] and command["selection"]["counts"]["act"] == 5
        )
        test = await tool(
            "fleet_decisions", scene="busy", panel="impact", filter="supplier"
        )
        assert test["page"]["items"][0]["delta"] == 81600
        assert test["forecast_revision"] == forward["forecast_revision"]
        partial = await tool("fleet_decisions", scene="late", panel="risk")
        assert partial["risk"]["fleet"]["cost"]["p90"] is None
        assert (
            await client.call_tool(
                "fleet_decisions", {"scene": "recovery", "elapsed": 480}
            )
        ).isError
        part = await tool("planning_dates", scene="busy")
        assert (
            forward["finished"] == forward["priced"] == 30
            and forward["placed"] == 50000
        )
        assert forward["plan_id"] == part["plan_id"] != econ["plan_id"]
        valve = next(p for p in part["availability"]["parts"] if p["capped"])
        assert (
            valve["ecd"] == "2031-02-12"
            and valve["used_at"] == "2031-01-23T11:00+00:00"
        )
        related = await tool("planning_dates", scene="busy", impact=valve["impact"])
        assert related["plan_id"] == part["plan_id"]
        assert related["effect"]["waiting_on_part"] == valve["successors"] + 1
        assert related["effect"]["items"][0]["key"] == valve["soi"]
        assert all(
            r["conditional"] and not r["committed"] for r in related["effect"]["items"]
        )
        projection = await tool(
            "fleet_work",
            timeline="outlook",
            scene="busy",
            status="Conditional",
            q=valve["soi"],
        )
        assert projection["total"] == 1 and projection["items"][0]["conditional"]
        firm = json.loads(
            (await client.read_resource("fgi://outlook/busy/dispatch")).contents[0].text
        )
        assert firm["plan_id"] == forward["plan_id"] and not any(
            x["job"] == valve["soi"] for x in firm["assignments"]
        )
        trace = await tool(
            "fleet_job", timeline="outlook", scene="busy", key=valve["soi"]
        )
        assert (
            trace["conditions"]["parts"] == [valve]
            and trace["conditions"]["conditional"]
        )
        tracking = await tool(
            "fleet_tracker", timeline="outlook", scene="busy", elapsed=479
        )
        assert (
            tracking["plan_id"] == firm["plan_id"]
            and tracking["score"] is None
            and any(p["changed"] for p in tracking["live_parts"])
        )
        assembly = await tool(
            "fleet_tracker",
            timeline="outlook",
            scene="busy",
            elapsed=479,
            level="mbu",
            unit="Assembly",
        )
        assert assembly["plan_id"] == firm["plan_id"] and assembly["to_review"] > 0
        assert {r["job"] for r in assembly["items"]} == {
            r["job"] for r in tracking["items"] if r["team"] == "work"
        }
        ledger = await tool("fleet_inspections", scene="busy", soi="CHECK-01")
        assert ledger["plan_id"] == firm["plan_id"]
        assert {r["line"] for r in ledger["checks"]} == {"0006", "0021"}
        detail = await tool("fleet_inspections", scene="busy", key="A06-CI-00")
        (check,) = detail["checks"]
        assert check["remaining"] == 18 and check["outstanding"] == 12
        assert (
            not check["can_validate"] and check["revalidation"]["status"] == "forecast"
        )
        reduced = await tool(
            "fleet_inspections",
            scene="removal",
            line="0006",
            soi="CHECK-01",
            timeline="control",
        )
        (check,) = reduced["checks"]
        assert (
            check["remaining"] == 0 and check["outstanding"] == 7 and check["writeup"]
        )
        assert not check["can_validate"]
        courses = await tool("fleet_training", scene="busy", window="day")
        assert courses["complete_cost"] and len(courses["packages"]) <= 5
        person = courses["packages"][0]["paths"][0]
        one = await tool("fleet_training", scene="busy", bemsid=person["bemsid"])
        assert one["plan_id"] == courses["plan_id"] and one["packages"]
        assert all(
            t["bemsid"] == person["bemsid"] for p in one["packages"] for t in p["paths"]
        )
        timers = await tool("fleet_runtime", scene="busy", timeline="outlook")
        assert timers["runs"][-1]["plan_id"] == firm["plan_id"]
        assert (
            timers["ordinary_count"] == 2
            and timers["runs"][-1]["board_s"] == forward["board_s"]
        )
        scores = await tool("fleet_performance", timeline="outlook", scene="late")
        assert scores["closed_through"] == "busy"
        answer = await tool("ask_focus", question="Fleet plan busy ECD cap")
        assert (
            "2031-01-23 06:00 ET" in answer["answer"]
            and answer["plan_id"] == forward["plan_id"]
        )
        crew = await tool("lead_assignments", bemsid="SIM-M004", soi="WO-4120")
        assert crew["items"][0]["choice"]["touches"] == [6]
        missed = await tool("trace_job", job_id="WO-4120", include_miss=True)
        assert missed["miss_impact"]["plan_id"] == plan["id"]
        (impact,) = missed["miss_impact"]["items"]
        assert impact["target_delta"] == 3360 and impact["fleet_delta"] is None
        worker = await tool("mechanic_history", bemsid="SIM-M028", soi="WO-4120")
        assert (
            worker["items"][0]["soi_touches"] == 9
            and not worker["items"][0]["on_shift"]
        )
        priority = await tool(
            "priority_work",
            level="team",
            unit="Structures",
            elapsed=360,
            view="attention",
        )
        assert priority["plan_id"] == plan["id"] and any(
            j["soi"] == "WO-4186" and j["observation"]["state"] == "Blocked"
            for j in priority["items"]
        )
        night = await resource("night/baseline")
        assert night["credit_date"] == "2031-03-19" and night["shift_number"] == 3
        day = await tool(
            "closed_performance", shift="following", period="day", date="2031-03-18"
        )
        assert day["summary"]["score"] == 86.7 and day["coverage"]["complete"]
        assert [r["shift_number"] for r in day["trend"]] == [3, 1, 2]
        ci = await tool("customer_inspections", shift="day", elapsed=360)
        first = ci["items"][0]["current"]
        assert first["open"] == 7 and first["estimated"] == 18
        assert (
            ci["plan_id"] != plan["id"] and ci["appointments"][0]["phase"] == "opening"
        )
        response = await tool("ask_focus", question="What about CHECK-01?", elapsed=360)
        assert (
            "18 estimated" in response["answer"]
            and response["revision"] == ci["revision"]
        )
        print(
            f"MCP stdio • {len(tools)} tools, {len(resources)} resources, {len(templates)} templates •",
            revision,
        )


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(check(), timeout=60))
