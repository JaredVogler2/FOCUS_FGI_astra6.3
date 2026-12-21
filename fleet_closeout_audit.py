"""Cross-check local improvement receipts without loading the optimization model.

Never infer global optimality from a neighborhood. The physical path checks
are additional to full hard-rule verification of both complete artifacts.
"""

from collections import Counter
from math import isfinite


def require(ok, why):
    if not ok:
        raise ValueError(why)


def count(k):
    return type(k) is int and k >= 0


def receipt(row, policy):
    attempts = row["trials"]
    closing = [t for t in attempts if t["name"] == "closeout"]
    if row["method"] != "closeout":
        require(not closing, "control entered a closeout search")
        return
    if row["status"] == "LIMIT" and not closing:
        return
    require(
        len(closing) == 1 and closing[0] is attempts[-1], "missing or extra closeout"
    )
    trial = closing[0]
    if row["status"] == "LIMIT" and trial["decision"] == "search cutoff":
        require(
            trial["delta"] is None and row["selected"] != "closeout",
            "credited an incomplete restricted solve",
        )
        return
    require(
        row["status"] == "VERIFIED"
        and trial["decision"] in ("accepted", "tie")
        and "slices" in trial["details"],
        "cannot accept an unavailable, failed or incomplete restricted solve",
    )
    details = trial["details"]
    slices = details["slices"]
    require(
        type(details["compact"]) is bool
        and (
            not details["compact"]
            or len(slices) == 1
            and row.get("placed", 0) <= policy["close_cells"]
        ),
        "invalid whole-calendar search",
    )
    maximum = 64 if details["compact"] else policy["close_width"]
    require(details["status"] == "COMPLETE" and slices, "missing restricted solve")
    edge = gained = changed = 0
    elapsed = 0.0
    for s in slices:
        require(
            all(
                count(s[x])
                for x in (
                    "lo",
                    "hi",
                    "nodes",
                    "improvement",
                    "variables",
                    "constraints",
                    "profiles",
                    "excluded",
                    "changed",
                )
            )
            and edge <= s["lo"] < s["hi"] <= s["lo"] + maximum
            and s["nodes"] <= policy["close_nodes"]
            and s["excluded"] <= s["profiles"] <= 128
            and (
                not s["profiles"]
                or s["excluded"] < s["profiles"]
                or (s["status"] == "NO_BETTER_VECTOR" and s["nodes"] == 0)
            )
            and type(s["seconds"]) in (int, float)
            and isfinite(s["seconds"])
            and s["seconds"] >= 0,
            "invalid window or budget",
        )
        require(
            s["status"]
            in ("RESTRICTED_OPTIMUM", "NO_BETTER_VECTOR", "NO_IMPROVEMENT_POSSIBLE")
            and (
                (s["status"] == "RESTRICTED_OPTIMUM")
                == (s["improvement"] > 0)
                == (s["changed"] > 0)
            )
            and (
                s["variables"] > 0
                and s["constraints"] > 0
                or s["status"] == "NO_IMPROVEMENT_POSSIBLE"
            ),
            "restricted solver failure or unsupported proof",
        )
        elapsed += s["seconds"]
        edge = s["hi"]
        gained += s["improvement"]
        changed += s["changed"]
    dispatch = details["dispatch"]
    require(
        elapsed <= trial["seconds"] + len(slices) * 0.00001
        and count(details["moved"])
        and count(details["same_time_reassigned"])
        and details["moved"] + details["same_time_reassigned"] == changed
        and bool(details["moved"]) == bool(gained)
        and set(dispatch) == {"kept", "changed", "removed", "added"}
        and all(count(x) for x in dispatch.values())
        and dispatch["changed"] + dispatch["added"] + dispatch["removed"] <= changed
        and dispatch["kept"] >= row["protected"]
        and dispatch["kept"] + dispatch["changed"] + dispatch["added"]
        == row["next_shift"],
        "unreconciled closeout work or timing",
    )
    delta = trial["delta"]
    require(
        delta
        and delta["comparable"] is True
        and trial["decision"] == ("accepted" if gained else "tie")
        and delta["covered_change"] == -gained
        and delta["total_change"] == (-gained if row["penalty"] is not None else None)
        and not delta["newly_blocked"]
        and trial["covered"] == row["known_priced"]
        and trial["subtotal"] == row["subtotal"]
        and trial["total"] == row["penalty"]
        and (row["selected"] == "closeout") == bool(gained),
        "restricted improvement differs from fleet repricing",
    )


def movements(c, old, new, row, policy):
    """Recreate every claimed time and crew change from the two physical plans.

    The pre-preference seats have already passed independent verification.
    Recompute the affected releases and local savings, including tiers, from
    the separately repriced aircraft. Treat every unpriced identity as fixed.
    """
    if row["status"] == "LIMIT":
        return
    items = row["trials"][-1]["details"]
    previous = {b.key: b for b in old.work}
    after = {b.key: b for b in new.work}
    require(
        previous.keys() == after.keys() and old.blocked == new.blocked,
        "closeout changed the operation census",
    )
    position = {s.start: i for i, s in enumerate(c.slots)}
    priced = {a for a, k in old.penalties.items() if k is not None}
    require(
        priced == {a for a, k in new.penalties.items() if k is not None}
        and all(old.finish[a] == new.finish[a] for a in old.finish if a not in priced),
        "closeout changed coverage or an unpriced release",
    )
    release = {}
    fixed = {b.key for b in c.locks}
    if c.inspections:
        fixed.update(c.inspections.activities)
        fixed.update(c.inspections.balances)
        fixed.update(tag.key for b in c.inspections.balances.values() for tag in b.tags)
    for k, b in previous.items():
        j = c.jobs[k]
        if j.aircraft in priced:
            release[j.aircraft] = max(position[b.start], release.get(j.aircraft, -1))
        if (
            j.aircraft not in priced
            or len(set(j.roles)) > 1
            or any(r.casefold() in ("lead", "mentor") for r in j.roles)
        ):
            fixed.add(k)
        for edge in j.parents:
            if edge.kind not in ("FS", "AFTER") or edge.lag:
                fixed.update((edge.parent, k))
    # Derive release intervals independently from the actual capacity plan.
    expected = []
    releases = sorted(set(release.values()))
    width, step = policy["close_width"], policy["close_group"]
    end = 0
    for index in range(step, len(releases) + step, step):
        final = releases[min(index, len(releases)) - 1]
        limit = releases[index] if index < len(releases) else len(c.slots)
        stop = min(limit, final + policy["close_after"] + 1)
        start = max(end, stop - width)
        if start <= final < stop:
            expected.append((start, stop))
        end = stop
    compact = (
        0 < len(c.slots) <= 64
        and 0 < len(previous) * len(c.slots) <= policy["close_cells"]
    )
    if compact:
        expected = [(0, len(c.slots))]
    require(
        items["compact"] == compact
        and expected == [(s["lo"], s["hi"]) for s in items["slices"]],
        "window set does not match verified releases",
    )
    belongs = {t: i for i, (lo, hi) in enumerate(expected) for t in range(lo, hi)}
    gain = Counter()
    for a in priced:
        difference = old.penalties[a] - new.penalties[a]
        if difference:
            require(release[a] in belongs, "charged an outside aircraft")
            gain[belongs[release[a]]] += difference
    edits = Counter()
    movement = 0
    dispatch = Counter(dict(kept=0, changed=0, removed=0, added=0))
    next_starts = {s.start for s in c.slots if s.shift == c.slots[0].shift}
    for k, old_booking in previous.items():
        new_booking = after[k]
        if c.is_operation(k):
            if old_booking.start in next_starts:
                dispatch[
                    "kept"
                    if old_booking == new_booking
                    else "changed"
                    if new_booking.start in next_starts
                    else "removed"
                ] += 1
            elif new_booking.start in next_starts:
                dispatch["added"] += 1
        if old_booking != new_booking:
            start, stop = position[old_booking.start], position[new_booking.start]
            require(
                k not in fixed
                and start in belongs
                and belongs[start] == belongs.get(stop)
                and (compact or abs(start - stop) <= policy["close_radius"]),
                "illegal displacement from prior incumbent",
            )
            edits[belongs[start]] += 1
            movement += start != stop
    require(
        items["dispatch"] == dict(dispatch)
        and items["moved"] == movement
        and items["same_time_reassigned"] == sum(edits.values()) - movement
        and all(
            (s["changed"], s["improvement"]) == (edits[i], gain[i])
            for i, s in enumerate(items["slices"])
        ),
        "closeout differs from physical schedules",
    )
