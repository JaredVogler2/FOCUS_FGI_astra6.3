"""Retrospective per-shift timings, derived only from accepted measurement rows."""

from datetime import datetime
from math import isfinite
from statistics import median

from fleet_evaluation import stages
from fleet_intake import require
from fleet_source import SCENES, ZONE
from shift_calendar import credit

KEYS = (
    "collection",
    "solver",
    "crew",
    "verification",
    "staging",
    "desktop",
    "phone",
    "forecast",
)
ORIGIN = "earlier_of_first_pull_or_cutoff"


def describe(doc):
    """Store only measured run metadata, never the full set of candidate plans."""
    return dict(
        commit=doc["git"],
        implementation=doc["implementation"],
        display=doc["display"],
        limit_s=doc["budget"]["limit_s"],
        verify_reserve_s=doc["budget"]["verify_s"],
        publication_reserve_s=doc["budget"]["publication_s"],
    )


def timing(r, limit_s):
    """Turn cumulative milestones into disjoint intervals. Forecast is separate."""
    cutoff = datetime.fromisoformat(r["cutoff"])
    ordinary = r["scene"] not in ("initial", "recovery")
    require(
        r["verified"] is True
        and r["preferences_preserved"] is True
        and r["credit"] == credit(cutoff, ZONE)
        and r["ordinary"] is ordinary
        and r["display_rows"] == r["next_shift"] + r["appointments"] > 0,
        "Unverified run or display",
    )
    steps = stages(r)
    require(
        all(
            type(t["elapsed"]) in (int, float) and isfinite(t["elapsed"]) for t in steps
        )
        and 0 <= r["pre_pull_s"] <= r["pull_s"] + 0.00001
        and r["pull_s"] <= r["incumbent_s"] <= r["solve_s"],
        "Invalid run milestones",
    )
    # The original gate is evaluated before rounding the board measurement.
    # At exactly 900.00000 the recorded decision retains that precision.
    gate = r["within_900s"]
    require(
        (not ordinary and gate is None)
        or (
            ordinary
            and type(gate) is bool
            and (r["board_s"] == limit_s or gate == (r["board_s"] < limit_s))
        ),
        "Contradictory readiness result",
    )
    data = r["inputs"]
    require(
        (data["fallback"] is True and r["fallback_verified"] == data["normalized"])
        or (data["fallback"] is False and r["fallback_verified"] is None),
        "Missing or unexpected fallback verification",
    )
    phases = [dict(key=k, **t) for k, t in zip(KEYS, steps, strict=True)]
    return dict(
        scene=r["scene"],
        cutoff=r["cutoff"],
        **r["credit"],
        plan_id=r["plan_id"],
        forecast_revision=r["forecast"],
        revision=data["normalized"],
        ordinary=ordinary,
        fallback=data["fallback"],
        mode=data["mode"],
        passed=gate,
        pre_pull_s=r["pre_pull_s"],
        board_s=r["board_s"],
        forecast_s=r["forecast_s"],
        first_incumbent_s=r["incumbent_s"],
        display_rows=r["display_rows"],
        open=data["open"],
        fetched=data["fetched"],
        reused=data["reused"],
        phases=phases,
    )


def history(replay, through):
    """A method's own timeline through an explicit cutoff. No mixing runs."""
    require(through in SCENES, "Unknown cutoff")
    meta = replay.run_info
    require(
        meta["display"] == "complete-chromium-1440-390" and meta["limit_s"] == 900,
        "Unmatched readiness protocol",
    )
    rows = []
    for key in SCENES[: SCENES.index(through) + 1]:
        r = replay.row(key)
        require(
            r["scene"] == key and r["method"] == replay.selected,
            "Unmatched method or cutoff",
        )
        rows.append(timing(r, meta["limit_s"]))
    normal = [x for x in rows if x["ordinary"]]
    worst = max(normal, key=lambda x: x["board_s"], default=None)
    return (
        replay.identity(through)
        | meta
        | dict(
            size=replay.size,
            origin=ORIGIN,
            runs=rows,
            ordinary_count=len(normal),
            passed_count=sum(x["passed"] for x in normal),
            fallback_count=sum(x["fallback"] for x in normal),
            median_board_s=median(x["board_s"] for x in normal) if normal else None,
            worst_board_s=worst["board_s"] if worst else None,
            worst_scene=worst["scene"] if worst else None,
        )
    )


def explain(model, scene):
    t = timing(model.row(scene), model.run_info["limit_s"])
    parts = {x["key"]: x["seconds"] for x in t["phases"]}
    delivery = sum(parts[k] for k in ("staging", "desktop", "phone"))
    checks = parts["crew"] + parts["verification"]
    gate = (
        ("Met" if t["passed"] else "Missed") + " the 15-minute limit."
        if t["ordinary"]
        else "Initial build or recovery, reported separately."
    )
    fallback = " Includes a verified full rebuild." if t["fallback"] else ""
    return (
        f"The complete verified board took {t['board_s']:.2f} seconds. "
        f"Collection and validation {parts['collection']:.2f} s, solving and candidate checks {parts['solver']:.2f} s, "
        f"crew and final checks {checks:.2f} s, board preparation and both displays {delivery:.2f} s. "
        f"The verified forecast took {t['forecast_s']:.2f} seconds from the same origin. "
        f"{gate}{fallback} Synthetic replay from the earlier of first pull or cutoff. Live database latency is unmeasured."
    )
