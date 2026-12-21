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
            check_edits(part["edits"], edits)
    require(prior == final and subtotal == row["subtotal"], "missing final booking")


def check_edits(witness, edits):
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


def check_batch(row, policy, trial):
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
    return gained


def after(trial):
    d = trial["details"]["dispatch"]
    return d["kept"] + d["changed"] + d["added"]


def selection(attempts):
    for t in reversed(attempts):
        if t["decision"] in ("incumbent", "accepted"):
            return t
    raise ValueError("missing verified incumbent before closeout")


def check_price(row, trial, difference):
    delta = trial["delta"]
    require(
        delta
        and delta["comparable"] is True
        and trial["decision"]
        == (
            "accepted"
            if difference < 0
            else "tie"
            if difference == 0
            else "more expensive"
        )
        and delta["covered_change"] == difference
        and delta["total_change"]
        == (difference if row["penalty"] is not None else None)
        and not any(
            delta[k]
            for k in (
                "newly_blocked",
                "lost_price",
                "gained_price",
                "lost_finish",
                "gained_finish",
            )
        )
        and trial["covered"] == row["known_priced"]
        and count(trial["subtotal"])
        and trial["total"] == (None if row["penalty"] is None else trial["subtotal"]),
        "restricted improvement differs from fleet repricing",
    )


def receipt(row, policy):
    """Validate the first proposal against capacity, then any restart against the winner."""
    attempts = row["trials"]
    closing = [t for t in attempts if t["name"] == "closeout"]
    retries = [t for t in attempts if t["name"] == "restart"]
    is_restart = row["method"] == "restart"
    if row["method"] not in ("closeout", "restart"):
        require(not closing and not retries, "control entered a closeout search")
        return
    if row["status"] == "LIMIT" and not closing:
        require(not retries, "second start before first batch")
        return
    require(
        len(closing) == 1
        and len(retries) <= int(is_restart)
        and attempts[-(1 + len(retries)) :] == closing + retries,
        "missing or extra closeout",
    )
    trial = closing[0]
    if row["status"] == "LIMIT":
        require(
            attempts[-1]["decision"] == "search cutoff"
            and attempts[-1]["delta"] is None
            and row["selected"] != attempts[-1]["name"],
            "credited an incomplete restricted solve",
        )
        if not retries:
            return
    else:
        require(
            row["status"] == "VERIFIED" and len(retries) == int(is_restart),
            "missing or failed search",
        )
    require(
        trial["decision"] in ("accepted", "tie")
        and "slices" in trial["details"]
        and "last_edits" not in trial["details"],
        "cannot accept an unavailable, failed or incomplete restricted solve",
    )
    prefix = attempts[: -(1 + len(retries))]
    control = selection(prefix)
    target = row | dict(subtotal=trial["subtotal"], next_shift=after(trial))
    gained = check_batch(target, policy, trial)
    check_price(row, trial, -gained)
    require(
        control["subtotal"] == trial["subtotal"] + gained
        and trial["blocked"] == control["blocked"],
        "wrong starting price or census",
    )
    winner = trial if gained else control
    dispatch = after(trial)
    if retries and row["status"] != "LIMIT":
        retry = retries[0]
        details = retry["details"]
        require(details.get("starting") == "capacity-0-roster", "wrong restart origin")
        sources = [t for t in prefix if t["name"] == "capacity-0-roster"]
        require(len(sources) <= 1, "duplicate seed")
        seed = sources[0] if sources else None
        if (
            seed is control
            or not seed
            or seed["decision"] not in ("accepted", "tie", "more expensive")
        ):
            require(
                retry["decision"] == "duplicate"
                and details
                == dict(
                    starting="capacity-0-roster",
                    reason="already selected" if seed is control else "unavailable",
                )
                and retry["delta"] is None
                and not retry["covered"]
                and retry["total"] is retry["subtotal"] is retry["blocked"] is None,
                "credited a missing or duplicate start",
            )
        else:
            require(
                seed["details"].get("mode") == "scarce"
                and seed["details"].get("conserve") is False
                and seed["covered"] == row["known_priced"]
                and retry["blocked"] == seed["blocked"] == control["blocked"]
                and seed["total"]
                == (None if row["penalty"] is None else seed["subtotal"])
                and retry["decision"] in ("accepted", "tie", "more expensive")
                and type(details.get("source_id")) is str
                and len(details["source_id"]) == 64
                and "slices" in details,
                "unverified or missing second start",
            )
            target = row | dict(subtotal=retry["subtotal"], next_shift=after(retry))
            decrease = check_batch(target, policy, retry)
            check_edits(
                details.get("last_edits"),
                sum(s["changed"] for s in stages(details, policy)[-1][1]),
            )
            require(
                retry["subtotal"] + decrease == seed["subtotal"], "wrong restart price"
            )
            difference = retry["subtotal"] - winner["subtotal"]
            check_price(row, retry, difference)
            if difference < 0:
                winner, dispatch = retry, after(retry)
    require(
        row["selected"] == winner["name"]
        and row["subtotal"] == winner["subtotal"]
        and row["penalty"] == winner["total"]
        and row["next_shift"] == dispatch,
        "published a different closeout decision",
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
        last = index + 1 == len(parts)
        if last and new is not None:
            final = new
        else:
            work = {b.key: b for b in prior.work}
            edits = details["last_edits"] if last else step["edits"]
            for k, start, *crew in edits:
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
    new = prior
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
            "net displacement differs from starting plan",
        )
    return new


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


def restart_path(c, capacity, closeout, saved, row, policy):
    """Rebuild the alternate origin and all its edits, including a losing proposal.

    The dispatcher recreates only the proposed starting order from primary
    facts. Verification and pricing are independent of the integer model.
    """
    from dataclasses import asdict
    from fleet_cost import compare, known_subtotal, priced
    from fleet_dispatch import Network
    from verify import verify
    from workload import digest, encode

    def physical(plan):
        return (
            {b.key: b for b in plan.work},
            plan.blocked,
            plan.finish,
            plan.penalties,
            plan.total,
        )

    if row["status"] == "LIMIT":
        return
    trial = row["trials"][-1]
    require(trial["name"] == "restart", "missing restart")
    expected = closeout
    if trial["decision"] != "duplicate":
        origin = next(t for t in row["trials"] if t["name"] == "capacity-0-roster")
        start = Network(c).generate(
            tuple(origin["details"]["order"]), mode="scarce", conserve=False
        )
        verify(c, start)
        info = trial["details"]
        require(
            digest(encode(sorted((b.key, b.start, b.crew) for b in start.work)))
            == info["source_id"]
            and origin["total"] == start.total
            and origin["subtotal"] == known_subtotal(start)
            and sorted(origin["covered"]) == sorted(priced(start))
            and compare(capacity, start).comparable
            and capacity.blocked.keys() == start.blocked.keys(),
            "reconstructed restart seed differs",
        )
        proposal = movements(c, start, None, row, policy)
        change = compare(closeout, proposal)
        require(
            proposal.total == trial["total"]
            and known_subtotal(proposal) == trial["subtotal"]
            and change.comparable
            and not change.newly_blocked
            and encode(asdict(change)) == encode(trial["delta"]),
            "second search differs from repriced proposal",
        )
        if change.covered_change < 0:
            expected = proposal
    require(
        physical(expected) == physical(saved), "published an unearned alternate plan"
    )
