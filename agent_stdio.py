"""Optional read-only MCP transport. Install mcp==1.29.0 to run."""

import json
from functools import lru_cache
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from contracts import catalog
from knowledge import Network
import inspection_view
from fleet_release import replay
from operations import customer, observe, snapshot
from management import mechanic_records, priority_records, rollup
from shift_cycle import Archive

mcp = FastMCP("FOCUS FGI • synthetic")
Shift = Literal["day", "second", "night", "following"]


@lru_cache(maxsize=4)
def model(shift: Shift):
    """Build the same synthetic cuts with an isolated in-memory archive."""
    archive = Archive(":memory:")
    return Network(snapshot(shift=shift, archive=archive)), archive.baselines[-1]


read = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)


@mcp.tool(annotations=read, structured_output=True)
def trace_job(
    job_id: str, shift: Shift = "day", include_miss: bool = False
) -> dict[str, Any]:
    """Trace a SOI to its aircraft, predecessors and shortages. Optionally model a missed shift assignment."""
    network = model(shift)[0]
    result = network.trace(job_id.upper())
    if include_miss:
        result["miss_impact"] = network.misses({"soi": job_id.upper()})
    return result


@mcp.tool(annotations=read, structured_output=True)
def ask_focus(
    question: str, context: str = "", shift: Shift = "day", elapsed: int | None = None
) -> dict[str, Any]:
    """Query the synthetic graph. Pass elapsed 0–479 to include intrashift evidence."""
    network, baseline = model(shift)
    view = observe(network.data, baseline, elapsed) if elapsed is not None else None
    return network.ask(question, context, progress=view)


@mcp.tool(annotations=read, structured_output=True)
def lead_assignments(
    aircraft: str = "",
    person: str = "",
    shift: Shift = "day",
    soi: str = "",
    line_number: str = "",
    bemsid: str = "",
) -> dict[str, Any]:
    """Find verified next-shift bookings by aircraft, SOI, line, BEMSID or full crew name."""
    network, baseline = model(shift)
    return {
        "revision": network.data["revision"],
        "plan_id": baseline.id,
        "credit_date": network.data["frozen"]["credit_date"],
        "shift_number": network.data["frozen"]["shift_number"],
        "items": [
            j
            for j in network.data["jobs"]
            if j["status"] == "This shift"
            and (not aircraft or j["aircraft"] == aircraft.upper())
            and (not person or person in j["crew"])
            and (not bemsid or bemsid.upper() in j["bemsids"])
            and (not soi or j["soi"] == soi.upper())
            and (not line_number or j["line_number"] == line_number)
        ],
    }


@mcp.tool(annotations=read, structured_output=True)
def mechanic_history(
    bemsid: str, soi: str = "", shift: Shift = "day"
) -> dict[str, Any]:
    """Read posted touches on exact SOIs. Off-shift history cannot qualify a mechanic."""
    data = model(shift)[0].data
    if not bemsid.strip():
        raise ValueError("Choose a synthetic BEMSID")
    return mechanic_records(
        data, {"bemsid": bemsid.upper(), **({"soi": soi.upper()} if soi else {})}
    )


@mcp.tool(annotations=read, structured_output=True)
def closed_performance(
    shift: Shift = "day",
    period: Literal["shift", "day", "range"] = "shift",
    date: str = "",
    start: str = "",
    end: str = "",
    duty: str = "all",
    level: str = "fgi",
    unit: str = "",
    group: str = "team",
    plan_id: str = "",
) -> dict[str, Any]:
    """Pool only closed shifts by credit date or inclusive range. Duty 3 starts the prior day at 22:00."""
    data = model(shift)[0].data
    q = dict(period=period, duty=duty, level=level, unit=unit, group=group)
    q.update(
        {
            k: v
            for k, v in dict(date=date, start=start, end=end, plan_id=plan_id).items()
            if v
        }
    )
    result = rollup(data, q)
    result["trend"] = [r for r in result["trend"] if r["selected"]]
    return result


@mcp.tool(annotations=read, structured_output=True)
def priority_work(
    shift: Shift = "day",
    elapsed: int | None = None,
    view: Literal["cutoff", "open", "attention"] = "cutoff",
    level: str = "fgi",
    unit: str = "",
) -> dict[str, Any]:
    """Review cutoff priorities or provisional open/attention rows for a team, position or MBU."""
    network, baseline = model(shift)
    progress = observe(network.data, baseline, elapsed) if elapsed is not None else None
    return priority_records(
        network.data, dict(view=view, level=level, unit=unit), progress
    )


@mcp.tool(annotations=read, structured_output=True)
def customer_inspections(shift: Shift = "day", elapsed: int = 0) -> dict[str, Any]:
    """Read the synthetic CI scenario, conditional workload, tag history and frozen crews. Elapsed 0–479."""
    return inspection_view.view(shift, elapsed)


Scene = Literal["initial", "quiet", "busy", "late", "removal", "fallback", "recovery"]


Timeline = Literal["outlook", "control"]


def measured(timeline: Timeline):
    if timeline == "outlook":
        from forward_release import replay as forward

        return forward()
    if timeline == "control":
        return replay()
    raise ValueError("Select one measured timeline")


@mcp.tool(annotations=read, structured_output=True)
def fleet_plan(scene: Scene = "busy") -> dict[str, Any]:
    """ECD-based Eastern fleet forecast and firm plan. Use timeline=outlook with fleet_work, fleet_job, fleet_tracker and fleet_performance. Match plan and availability revisions."""
    return measured("outlook").summary(scene)


@mcp.tool(annotations=read, structured_output=True)
def planning_dates(
    scene: Scene = "busy", impact: str = "", offset: int = 0
) -> dict[str, Any]:
    """Inspect supplier ECD, three-week limit, scheduling date and actual arrival. Pass an exact impact from availability.parts to follow its linked jobs and overlapping conditions. Page with effect.next_offset."""
    return measured("outlook").parts(scene, impact=impact, offset=offset)


@mcp.tool(annotations=read, structured_output=True)
def fleet_economics(scene: Scene = "removal") -> dict[str, Any]:
    """Historical arrivals-only control for one Eastern cutoff. For ECD projections use fleet_plan."""
    return replay().summary(scene)


@mcp.tool(annotations=read, structured_output=True)
def fleet_study(
    cohort: str = "all", against: str = "baseline", timeline: Timeline = "control"
) -> dict[str, Any]:
    """Compare matched methods within one timeline. Use outlook for ECD projections or control for arrivals only. Cohort is all, unseen, or a returned key. A partial change covers only common priced aircraft."""
    from fleet_study_view import results

    return results(cohort=cohort, against=against, timeline=timeline)


@mcp.tool(annotations=read, structured_output=True)
def fleet_inspections(
    scene: Scene = "busy",
    aircraft: str = "",
    line: str = "",
    soi: str = "",
    key: str = "",
    level: Literal["team", "superintendent", "mbu", "fgi"] = "fgi",
    unit: str = "",
    timeline: Timeline = "outlook",
) -> dict[str, Any]:
    """Internal Quality evidence for one measured cutoff. Filter by exact aircraft, zero-padded line, repeating SOI or unique job or finding key. Only firm appointments belong to the shift. For the smaller role exercise use customer_inspections."""
    from fleet_inspection import select_checks

    return select_checks(
        measured(timeline),
        scene,
        aircraft=aircraft,
        line=line,
        soi=soi,
        key=key,
        level=level,
        unit=unit,
    )


@mcp.tool(annotations=read, structured_output=True)
def fleet_training(
    scene: Scene = "busy",
    window: Literal["shift", "day", "week"] = "day",
    level: Literal["team", "superintendent", "mbu", "fgi"] = "fgi",
    unit: str = "",
    bemsid: str = "",
    offset: int = 0,
    timeline: Timeline = "outlook",
) -> dict[str, Any]:
    """Prioritize certification coverage over 1, 3 or 21 shifts. Filter by organization or exact synthetic BEMSID. Read five packages and at most three paths each. No dispatch authority."""
    from fleet_training import highlights

    return highlights(
        measured(timeline),
        scene,
        window=window,
        level=level,
        unit=unit,
        bemsid=bemsid,
        offset=offset,
    )


@mcp.tool(annotations=read, structured_output=True)
def fleet_performance(
    scene: Scene = "removal",
    period: Literal["shift", "day", "range"] = "shift",
    opening: Scene | None = None,
    date: str | None = None,
    start: str | None = None,
    end: str | None = None,
    duty: Literal["1", "2", "3", "all"] | None = None,
    group: Literal["team", "superintendent", "mbu"] = "team",
    level: Literal["team", "superintendent", "mbu", "fgi"] = "fgi",
    unit: str = "",
    timeline: Timeline = "control",
) -> dict[str, Any]:
    """Use timeline=outlook for the ECD plan. Compare frozen SOIs with the next known snapshot. Use opening for one closed shift, date for a credited day, start and end for a range. A synthetic rotation supplies positions and MBUs."""
    from fleet_results import performance

    options = dict(
        period=period,
        opening=opening,
        date=date,
        start=start,
        end=end,
        duty=duty,
        group=group,
        level=level,
        unit=unit,
    )
    # Match the REST request with omitted filters. At the initial snapshot
    # there are no closed rows to group and no implicit grade.
    defaults = {"level": "fgi", "group": "team", "unit": ""}
    return performance(
        measured(timeline),
        scene,
        **{k: v for k, v in options.items() if v is not None and defaults.get(k) != v},
    )


@mcp.tool(annotations=read, structured_output=True)
def fleet_work(
    scene: Scene = "removal",
    q: str = "",
    aircraft: str = "",
    status: Literal["", "Committed", "Forecast", "Blocked", "Conditional"] = "",
    focus: Literal["", "critical", "protected", "unknown", "development"] = "",
    offset: int = 0,
    timeline: Timeline = "control",
) -> dict[str, Any]:
    """Use timeline=outlook for conditional work on the ECD plan. Read 50 real SOIs per page. Use focus only for committed work. Follow next_offset within this cutoff."""
    return measured(timeline).page(
        scene, q=q, aircraft=aircraft.upper(), status=status, offset=offset, focus=focus
    )


@mcp.tool(annotations=read, structured_output=True)
def fleet_runtime(
    scene: Scene = "recovery", timeline: Timeline = "outlook"
) -> dict[str, Any]:
    """Measured shift runtimes through scene, with collection, solver, checks, display and forecast. The ordinary 900-second gate includes fallback. Archived synthetic measurements only."""
    from run_times import history

    return history(measured(timeline), scene)


@mcp.tool(annotations=read, structured_output=True)
def fleet_decisions(
    scene: Scene = "busy",
    panel: Literal["overview", "interventions", "impact", "risk"] = "overview",
    elapsed: int = 360,
    level: Literal["team", "superintendent", "mbu", "fgi"] = "fgi",
    unit: str = "",
    aircraft: str = "",
    filter: str = "",
    q: str = "",
    offset: int = 0,
) -> dict[str, Any]:
    """Read synthetic ECD command views. Interventions are as of elapsed minutes and never replan. Impact compares one verified forecast alternative at a time, never sum effects. Risk uses illustrative weighted paths. Costs stay fleet-wide. Follow next_offset in page."""
    from decision_service import get

    return get(
        measured("outlook"),
        scene,
        panel=panel,
        elapsed=elapsed,
        level=level,
        unit=unit,
        aircraft=aircraft,
        filter=filter,
        q=q,
        offset=offset,
    )


@mcp.tool(annotations=read, structured_output=True)
def fleet_tracker(
    scene: Scene = "removal",
    elapsed: int = 360,
    team: str = "",
    timeline: Timeline = "control",
    level: Literal["team", "superintendent", "mbu", "fgi"] = "fgi",
    unit: str = "",
) -> dict[str, Any]:
    """Use timeline=outlook for the ECD plan. Observe posted evidence on a frozen plan. Use minute 480 only with a following cutoff. Use level and unit for an opening reporting group, or team alone. Review order flags exceptions. An aircraft's 8-hour sensitivity is shared across SOIs and cannot be summed."""
    from fleet_follow import tracker

    return tracker(measured(timeline), scene, elapsed, team, level=level, unit=unit)


@mcp.tool(annotations=read, structured_output=True)
def fleet_job(scene: Scene, key: str, timeline: Timeline = "control") -> dict[str, Any]:
    """Use timeline=outlook for the ECD plan. Follow the job key from fleet_work to its prerequisites, successors and hard requirements at the same cutoff."""
    from fleet_follow import job

    return job(measured(timeline), scene, key)


@mcp.resource("fgi://outlook/{scene}/dispatch", mime_type="application/json")
def outlook_dispatch(scene: Scene) -> str:
    """Firm SOIs and appointments on the ECD plan, excluding conditional bookings."""
    return json.dumps(measured("outlook").frozen(scene))


@mcp.resource("fgi://fleet/{scene}/dispatch", mime_type="application/json")
def fleet_dispatch(scene: Scene) -> str:
    """Frozen SOIs, appointments, plan and source IDs for the selected economic method."""
    return json.dumps(replay().frozen(scene))


@mcp.resource("fgi://snapshot/customer", mime_type="application/json")
def outlook() -> str:
    """Customer projection without internal staffing or economics."""
    return json.dumps(customer(model("day")[0].data))


@mcp.resource("fgi://snapshot/sources", mime_type="application/json")
def authorities() -> str:
    """Revision, simulated cutoff and owners of the evidence."""
    return json.dumps(catalog(model("day")[0].data))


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
