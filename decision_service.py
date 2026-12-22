"""One read model for the synthetic management, intervention and risk views.

The opening and its price study stay fixed. Only observation time and the
organization lens vary. A scope never turns fleet exposure into a team charge.
"""

from collections import Counter
from functools import lru_cache
import logging

import decision_data
from decision_data import STUDY, IMPACTS, Unavailable
from etrac import stamp
from fleet_follow import tracker
from fleet_intake import require
from fleet_organization import directory
from fleet_results import pair
from fleet_source import SCENES, CAL
from interventions import ORDER, Policy, prioritize, group
from management import aggregate, scope
from run_times import timing

VERSION = "fgi-decisions-v1"
PANELS = ("overview", "interventions", "impact", "risk")
PAGE = 20
FILTERS = (
    "scene",
    "panel",
    "elapsed",
    "level",
    "unit",
    "filter",
    "q",
    "aircraft",
    "offset",
)
POLICY = Policy()


def trend(model, scene):
    """Separate changing fleet populations from matched aircraft movements."""
    rows = []
    for s in SCENES[: SCENES.index(scene) + 1]:
        r = model.row(s)
        prices, ends = r["prices"], r["finishes"]
        unknown = sorted(k for k in prices if prices[k] is None or ends[k] is None)
        require(
            r["verified"]
            and set(prices) == set(ends)
            and (
                r["penalty"] is None
                if unknown
                else r["penalty"] == sum(prices.values())
            ),
            "Unexpected outcome coverage",
        )
        rows.append(
            dict(
                scene=s,
                cutoff=r["cutoff"],
                **r["credit"],
                aircraft=len(ends),
                unknown=unknown,
                priced=len(ends) - len(unknown),
                total=r["penalty"],
                subtotal=r["subtotal"],
            )
        )
    now = model.row(scene)
    prior = model.row(rows[-2]["scene"]) if len(rows) > 1 else None
    prev = set(prior["prices"]) if prior else set()
    current = set(now["prices"])
    delta = None
    if (
        prior
        and prev == current
        and prior["penalty"] is not None
        and now["penalty"] is not None
    ):
        delta = now["penalty"] - prior["penalty"]
    return dict(
        history=rows,
        previous=rows[-2]["scene"] if prior else None,
        difference=delta,
        added=sorted(current - prev) if prior else [],
        exited=sorted(prev - current),
    )


def movement(model, scene, visible):
    i = SCENES.index(scene)
    if not i:
        return []
    before, after = model.row(SCENES[i - 1]), model.row(scene)
    result = []
    for a in set(visible).intersection(before["prices"]):
        lo, hi = before["finishes"][a], after["finishes"][a]
        old, new = before["prices"][a], after["prices"][a]
        if lo is None or hi is None or lo == hi:
            continue
        result.append(
            dict(
                aircraft=a,
                minutes=hi - lo,
                before=stamp(lo),
                after=stamp(hi),
                delta=new - old if old is not None and new is not None else None,
            )
        )
    return sorted(result, key=lambda x: (-abs(x["minutes"]), x["aircraft"]))


def results(model, scene, level, unit, closed):
    """Original closed score. Only the adjacent snapshot can close this shift."""
    n = SCENES.index(scene) + int(closed)
    result = []
    for s in SCENES[:n]:
        teams, meta = pair(model, s)
        selected = [t for t in teams if level == "fgi" or t[level] == unit]
        if not selected:
            continue
        ledger = aggregate(selected)
        result.append(
            dict(
                scene=s,
                cutoff=meta["cutoff"],
                credit_date=meta["credit_date"],
                shift_number=meta["shift_number"],
                closed_at=meta["closed_at"],
                **{
                    k: ledger[k]
                    for k in (
                        "B",
                        "E",
                        "P",
                        "X",
                        "S",
                        "score",
                        "planned",
                        "earned",
                        "unresolved",
                    )
                },
            )
        )
    return result


def search(items, query):
    fields = (
        "job",
        "key",
        "case",
        "soi",
        "owner",
        "cause",
        "team",
        "aircraft",
        "parent",
    )
    value = query.strip().casefold()
    if not value:
        return items

    def matches(item):
        words = [str(item.get(f) or "") for f in fields]
        words.extend(item.get("bemsids", ()))
        material = item.get("material")
        if material:
            words.extend([material["impact"], material["line"], material["part"]])
        return any(value in word.casefold() for word in words)

    return [x for x in items if matches(x)]


def paged(rows, offset):
    require(offset == 0 or offset < len(rows), "Choose a valid page")
    return dict(
        count=len(rows),
        offset=offset,
        next_offset=offset + PAGE if offset + PAGE < len(rows) else None,
        items=rows[offset : offset + PAGE],
    )


def number(value):
    if (
        isinstance(value, str)
        and value.isascii()
        and value.isdecimal()
        and len(value) <= 5
    ):
        value = int(value)
    require(type(value) is int and 0 <= value <= 50_000, "Invalid decision offset")
    return value


@lru_cache(maxsize=len(SCENES))
def opening_metrics(model, scene):
    t = timing(model.row(scene), model.run_info["limit_s"])
    return {
        k: t[k]
        for k in (
            "board_s",
            "forecast_s",
            "fallback",
            "ordinary",
            "passed",
            "open",
            "display_rows",
        )
    }


def get(
    model,
    scene="busy",
    *,
    panel="overview",
    elapsed=360,
    level="fgi",
    unit="",
    filter="",
    q="",
    aircraft="",
    offset=0,
):
    offset = number(offset)
    require(
        all(
            isinstance(f, str) for f in (scene, panel, level, unit, filter, q, aircraft)
        )
        and panel in PANELS
        and len(q) <= 80
        and q.isprintable()
        and len(unit) <= 80,
        "Choose a valid decision query",
    )
    require(
        (panel in ("impact", "interventions") or not (filter or q or offset))
        and (not filter or filter in (ORDER if panel == "interventions" else IMPACTS))
        and (panel != "overview" or not aircraft),
        "Unsupported decision filter",
    )
    identity = model.identity(scene)
    org = directory(identity)
    selected = scope(org["paths"], dict(level=level, unit=unit))
    members = {r["team"] for r in org["paths"] if selected(r)}
    require(
        members and (not aircraft or aircraft in model.row(scene)["prices"]),
        "Unknown scope or aircraft",
    )
    elapsed = number(elapsed)
    require(
        elapsed <= CAL.value and not (elapsed == CAL.value and scene == SCENES[-1]),
        "Outside the available observations",
    )
    # Select the entire board first. Team filtering may not erase predecessor evidence.
    current = tracker(model, scene, elapsed)
    require(
        all(current[k] == v for k, v in identity.items()), "Mismatched tracker identity"
    )
    try:
        data = decision_data.read(model, scene)
    except Unavailable:
        logging.getLogger(__name__).warning("Decision study unavailable for %s", scene)
        data = None
    economics = decision_data.impacts(data, members) if data else []
    counts = decision_data.scope_counts(data, members) if data else None
    focus = sorted(counts) if counts is not None else []
    if aircraft and data:
        require(aircraft in focus, "No such aircraft in this scope")
    actions = prioritize(current, members, economics, policy=POLICY)
    total = group(actions)
    protected = sum(x["protected"] for x in actions)
    now = (
        identity
        | org
        | dict(
            contract=VERSION,
            panel=panel,
            elapsed=elapsed,
            asof=current["asof"],
            has_following=current["has_following"],
            closed=current["closed"],
            level=level,
            unit=unit,
            filter=filter,
            q=q,
            aircraft=aircraft,
            authority="read-only",
            economic_scope="fleet",
            policy=dict(
                response_minutes=POLICY.response_minutes,
                refresh_minutes=POLICY.refresh_minutes,
            ),
            study=dict(
                id=STUDY,
                available=data is not None,
                revision=decision_data.DIGESTS.get(scene) if data else None,
                issue=None
                if data
                else "Verified scenarios unavailable for this opening.",
            ),
            fleet=trend(model, scene),
            runtime=opening_metrics(model, scene).copy(),
            selection=dict(
                aircraft=focus,
                open=sum(counts.values()) if data else None,
                commitments=len(actions),
                protected=protected,
                due=sum(x["due"] for x in actions),
                **total,
            ),
        )
    )
    if panel == "overview":
        prices = model.row(scene)["prices"]
        changes = movement(model, scene, focus)
        risk = decision_data.exposure(data, focus) if data else None
        return now | dict(
            scores=results(model, scene, level, unit, current["closed"]),
            priority=[r for r in actions if r["tier"] in ("act", "watch", "handoff")][
                :5
            ],
            biggest=[r for r in economics if r["delta"] is not None and r["delta"] > 0][
                :3
            ],
            later=[r for r in changes if r["minutes"] > 0],
            earlier=[r for r in changes if r["minutes"] < 0],
            exposure=[
                dict(aircraft=a, price=prices[a])
                for a in sorted(
                    focus, key=lambda a: (prices[a] is None, -(prices[a] or 0), a)
                )[:3]
            ],
            risk=None
            if risk is None
            else dict(fleet=risk["fleet"], aircraft=risk["aircraft"][:3]),
        )
    if panel == "risk":
        return now | dict(
            risk=decision_data.exposure(data, [aircraft] if aircraft else focus)
            if data
            else None
        )
    key = "tier" if panel == "interventions" else "kind"
    source = actions if panel == "interventions" else economics
    matches = search(
        [r for r in source if not aircraft or r["aircraft"] == aircraft], q
    )
    buckets = dict(Counter(r[key] for r in matches))
    subset = [r for r in matches if not filter or r[key] == filter]
    page = None if panel == "impact" and not data else paged(subset, offset)
    return now | dict(buckets=buckets, page=page)
