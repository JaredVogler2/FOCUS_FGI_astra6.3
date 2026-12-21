"""Conservative, integer-only comparisons of each plan to its own lower bound.

Use only after matching the decision and source identities. No statistic
combines a covered subtotal with a whole-fleet charge.
"""

from fleet_decision import change
from fleet_intake import require


def limits(baseline, selected, lower):
    """Bound the room for improvement and the fraction already captured.

    For lower <= optimum <= selected <= control, the control can improve
    by no more than control - lower. Truncate the demonstrated share down
    and round the relative gap up. A zero denominator means no ratio.
    """
    total, partial = change(baseline, selected)
    cost = selected["subtotal"]
    initial = baseline["subtotal"]
    full = total is not None
    eligible = set(selected["finishes"])
    require(
        eligible == set(baseline["finishes"])
        and eligible >= set(selected["known_finished"]) >= set(selected["known_priced"])
        and full == (eligible == set(selected["known_priced"]))
        and all(type(x) is int for x in (lower, cost, initial))
        and 0 <= lower <= cost <= initial
        and (total if full else partial) == cost - initial
        and (not full or (baseline["penalty"], selected["penalty"]) == (initial, cost)),
        "Unmatched bound, cost or baseline",
    )
    remaining = cost - lower
    return dict(
        full=full,
        lower=lower,
        remaining=remaining,
        upper_bp=(remaining * 10000 + lower - 1) // lower if lower else None,
        baseline_total=initial if full else None,
        reduction=initial - cost if full else None,
        captured_bp=(initial - cost) * 10000 // (initial - lower)
        if full and initial > lower
        else None,
    )


def join(rows, method, stored):
    """Require complete artifact identity, costs, masks and dispatched work."""
    controls = {r["scene"]: r for r in rows if r["method"] == "baseline"}
    selected = {r["scene"]: r for r in rows if r["method"] == method}
    require(
        len(controls) == len(selected) == len(stored) > 0
        and sum(r["method"] == "baseline" for r in rows) == len(controls)
        and sum(r["method"] == method for r in rows) == len(selected)
        and list(controls) == list(selected) == [s["scene"] for s in stored],
        "Unmatched proof calendar",
    )
    out = {}
    for cert in stored:
        scene = cert["scene"]
        r = selected[scene]
        before = controls[scene]
        limit = limits(before, r, cert["covered_bound"])
        lower = limit["lower"]
        require(
            cert["forecast"] == r["forecast"]
            and all(
                type(value) is int and value >= 0
                for value in (
                    cert["cycle_bound"],
                    cert["certificate"]["lower"],
                    cert["reverse"]["lower"],
                    cert["suffix"]["lower"],
                )
            )
            and cert["normalized"] == r["inputs"]["normalized"]
            and cert["eligible"] == len(r["finishes"])
            and cert["priced"] == r["known_priced"]
            and cert["penalty"] == r["penalty"]
            and cert["subtotal"] == r["subtotal"]
            and cert["cycle_bound"] == r["bound"]["covered"]
            and cert["full_bound"] == (lower if limit["full"] else None)
            and cert["upper_bp"] == limit["upper_bp"]
            and lower
            == max(
                cert["cycle_bound"],
                cert["certificate"]["lower"],
                cert["reverse"]["lower"],
                cert["suffix"]["lower"],
            )
            and cert["limits"] == limit,
            "Offline proof differs from the selected forecast",
        )
        out[scene] = limit
    return out


def summarize(records):
    full = [x for x in records if x["full"]]
    ratios = [x["captured_bp"] for x in full if x["captured_bp"] is not None]
    gaps = [x["upper_bp"] for x in full]
    return dict(
        full=len(full),
        partial=len(records) - len(full),
        ratios=len(ratios),
        max_remaining=max((x["remaining"] for x in full), default=None),
        worst_bp=max(gaps) if gaps and None not in gaps else None,
        minimum_captured_bp=min(ratios, default=None),
    )
