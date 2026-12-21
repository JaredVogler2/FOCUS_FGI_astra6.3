"""Read-only exposure if a supplier delivers on the uncapped ECD.

An arrival is required for the real job and the job must precede that
aircraft's milestone. Ignore all processing time and downstream contention.
This gives a conservative floor on the affected aircraft's own extra charge
if the original date holds. This diagnostic never changes the scheduling date.
"""

from etrac import minute, stamp
from fleet_intake import require
from fleet_release import exposure
from fleet_source import ZONE
from forward_supply import on_date


def supplier_risk(part, row, terms):
    if not part["capped"] or not part["restricted"] or not part["ecd"]:
        return None
    day = part["ecd"]
    # For a date-only supplier report midnight is the earliest possible
    # arrival on that day, irrespective of any internal receiving buffer.
    due = on_date(day, ZONE, 0) if len(day) == 10 else minute(day)
    start = minute(part["scheduled"]) if part["scheduled"] else None
    a = part["aircraft"]
    require(
        a in row["finishes"] and not part["actual_arrival"],
        "Expected an open capped impact on a forecast aircraft",
    )
    finish = row["finishes"][a]
    price = row["prices"][a]
    first, latest = row["inputs"]["anchor"][a]
    lag = terms["lag"]
    require(type(lag) is int and lag >= 0, "Expected a non-negative milestone lag")
    slip = None if finish is None else max(0, due + lag - finish)
    charge = None
    if price is not None and slip is not None:
        charge = exposure(terms, first, latest, finish, price, minutes=slip)
        require(charge >= 0, "Nonmonotone penalty")
    return dict(
        supplier_at=stamp(due),
        booking_gap_minutes=max(0, due - start) if start is not None else None,
        forecast_milestone=stamp(finish) if finish is not None else None,
        minimum_slip_minutes=slip,
        minimum_aircraft_penalty_increase=charge,
    )
