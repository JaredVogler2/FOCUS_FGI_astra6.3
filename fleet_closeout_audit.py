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


def stages(details, policy):
    """Check registration before trusting stage boundaries or a physical delta."""
    items = details["slices"]
    expected = 1 if details["compact"] else policy["close_passes"]
    if expected == 1:
        require(
            all(field not in details for field in ("passes", "revisits", "restored")),
            "extra search pass",
        )
        return [(details, items)]
    passes = details.get("passes")
    require(
        type(passes) is list and len(passes) == expected,
        "missing search pass",
    )
    cursor, result = 0, []
    for i, stage in enumerate(passes):
        require(
            count(stage["offset"])
            and stage["offset"] == i % policy["close_group"]
            and count(stage["count"])
            and stage["count"] > 0
            and ("edits" in stage) == (i + 1 < expected),
            "invalid grouping or missing intermediate evidence",
        )
        end = cursor + stage["count"]
        require(end <= len(items), "pass missing windows")
        result.append((stage, items[cursor:end]))
        cursor = end
    require(cursor == len(items), "unclaimed windows")
    return result


def dispatch_check(stage, touched, protected):
    dispatch = stage["dispatch"]
    require(
        count(stage["moved"])
        and count(stage["same_time_reassigned"])
        and stage["moved"] + stage["same_time_reassigned"] == touched
        and set(dispatch) == {"kept", "changed", "removed", "added"}
        and all(count(x) for x in dispatch.values())
        and dispatch["changed"] + dispatch["added"] + dispatch["removed"] <= touched
        and dispatch["kept"] >= protected,
        "unreconciled closeout work",
    )
    common = dispatch["kept"] + dispatch["changed"]
    return common + dispatch["removed"], common + dispatch["added"]


def check_passes(row, details, parts, changed, gained):
    """Reconcile each intermediate price, dispatch count and gross edit total."""
    net = changed
    if len(parts) > 1:
        repeated, restored = details["revisits"], details["restored"]
        require(
            count(repeated) and count(restored) and restored <= repeated <= changed,
            "invalid repeated or restored booking count",
        )
        net -= repeated + restored
    first, final = dispatch_check(details, net, row["protected"])
    require(
        final == row["next_shift"] and bool(details["moved"]) == bool(gained),
        "wrong total displacement or next dispatch count",
    )
    if len(parts) == 1:
        return
    subtotal = row["subtotal"] + gained
    prior = first
    for part, items in parts:
        edits = sum(s["changed"] for s in items)
        amount = sum(s["improvement"] for s in items)
        subtotal -= amount
        before, after = dispatch_check(part, edits, row["protected"])
        require(
            before == prior
            and bool(part["moved"]) == bool(amount)
            and part["subtotal"] == subtotal
            and part["total"] == (None if row["penalty"] is None else subtotal),
            "pass does not reconcile to fleet totals",
        )
        prior = after
        if "edits" in part:
            witness = part["edits"]
            require(
                type(witness) is list
                and len(witness) == edits
                and all(
                    type(b) is list
                    and len(b) >= 3
                    and type(b[0]) is str
                    and type(b[1]) is int
                    and all(type(n) is str for n in b[2:])
                    for b in witness
                )
                and [b[0] for b in witness] == sorted({b[0] for b in witness}),
                "missing, malformed or repeated edit",
            )
    require(prior == final and subtotal == row["subtotal"], "missing final booking")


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
    parts = stages(details, policy)
    gained = changed = 0
    elapsed = 0.0
    for _, items in parts:
        edge = 0
        for s in items:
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
    require(
        elapsed <= trial["seconds"] + len(slices) * 0.00001,
        "unreconciled closeout timing",
    )
    check_passes(row, details, parts, changed, gained)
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
    from fleet_oracle import candidate
    from model import Booking
    from verify import verify

    details = row["trials"][-1]["details"]
    parts = stages(details, policy)
    beginning = {b.key: b for b in old.work}
    touched = set()
    prior = old
    repeated = 0
    for index, (step, windows) in enumerate(parts):
        if index + 1 == len(parts):
            final = new
        else:
            work = {b.key: b for b in prior.work}
            for k, start, *crew in step["edits"]:
                value = Booking(k, start, tuple(crew))
                require(k in work and work[k] != value, "invented or redundant edit")
                work[k] = value
            final = candidate(c, work.values(), prior.blocked)
            verify(c, final)
        if len(parts) > 1:
            require(
                final.total == step["total"]
                and sum(v for v in final.penalties.values() if v is not None)
                == step["subtotal"],
                "intermediate physical price mismatch",
            )
        edited = check_window_edits(
            c,
            prior,
            final,
            step,
            windows,
            details["compact"],
            policy,
            index % policy["close_group"],
        )
        repeated += len(touched.intersection(edited))
        touched.update(edited)
        prior = final
    if len(parts) > 1:
        net = [b for b in new.work if beginning[b.key] != b]
        changed_time = sum(beginning[b.key].start != b.start for b in net)
        require(
            repeated == details["revisits"]
            and len(touched) - len(net) == details["restored"]
            and changed_time == details["moved"]
            and len(net) - changed_time == details["same_time_reassigned"]
            and shift_delta(c, beginning, {b.key: b for b in new.work})
            == details["dispatch"],
            "net displacement differs from capacity plan",
        )


def shift_delta(c, previous, after):
    dispatch = Counter(dict(kept=0, changed=0, removed=0, added=0))
    starts = {s.start for s in c.slots if s.shift == c.slots[0].shift}
    for k, before in previous.items():
        if not c.is_operation(k):
            continue
        current = after[k]
        if before.start in starts:
            dispatch[
                "kept"
                if before == current
                else "changed"
                if current.start in starts
                else "removed"
            ] += 1
        elif current.start in starts:
            dispatch["added"] += 1
    return dict(dispatch)


def check_window_edits(c, old, new, items, windows, compact_claim, policy, offset):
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
    for index in range(offset or step, len(releases) + step, step):
        final = releases[min(index, len(releases)) - 1]
        limit = releases[index] if index < len(releases) else len(c.slots)
        stop = min(limit, final + policy["close_after"] + 1)
        start = max(end, stop - width)
        if start <= final < stop:
            expected.append((start, stop))
        end = stop
        if index >= len(releases):
            break
    compact = (
        0 < len(c.slots) <= 64
        and 0 < len(previous) * len(c.slots) <= policy["close_cells"]
    )
    if compact:
        expected = [(0, len(c.slots))]
    require(
        compact_claim == compact and expected == [(s["lo"], s["hi"]) for s in windows],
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
    changed = set()
    for k, old_booking in previous.items():
        new_booking = after[k]
        if old_booking != new_booking:
            changed.add(k)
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
        items["dispatch"] == shift_delta(c, previous, after)
        and items["moved"] == movement
        and items["same_time_reassigned"] == sum(edits.values()) - movement
        and all(
            (s["changed"], s["improvement"]) == (edits[i], gain[i])
            for i, s in enumerate(windows)
        ),
        "closeout differs from physical schedules",
    )
    return changed
