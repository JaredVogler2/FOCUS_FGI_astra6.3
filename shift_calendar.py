"""Physical planning time and performance credit date have distinct meanings."""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo


def credit(instant, zone):
    """A shift starting at local 22:00 is third shift of the next calendar day."""
    if instant.utcoffset() is None:
        raise ValueError("A timezone-aware physical time is required")
    try:
        local = instant.astimezone(ZoneInfo(zone))
    except OverflowError as exc:
        raise ValueError("Date outside calendar") from exc
    if local.hour >= 22 or local.hour < 6:
        number = 3
    elif local.hour < 14:
        number = 1
    else:
        number = 2
    try:
        day = local.date() + timedelta(days=int(local.hour >= 22))
    except OverflowError as exc:
        raise ValueError("Date outside calendar") from exc
    return {"shift_number": number, "credit_date": day.isoformat()}


def window(day, number, zone):
    """Return the local, half-open physical interval for a credited day and shift."""
    hour = {1: 6, 2: 14, 3: 22}
    if type(number) is not int or number not in hour:
        raise ValueError("Shift must be 1, 2 or 3")
    start = datetime.combine(
        day - timedelta(days=int(number == 3)), time(hour[number]), ZoneInfo(zone)
    )
    return start, start + timedelta(hours=8)


def describe(instant, zone):
    """Credit an offset-aware physical timestamp using the site's clock."""
    identity = credit(instant, zone)
    day = datetime.fromisoformat(identity["credit_date"]).date()
    try:
        start, end = window(day, identity["shift_number"], zone)
    except OverflowError as exc:
        raise ValueError("Date outside calendar") from exc
    return {
        **identity,
        "zone": zone,
        "physical_at": instant.astimezone(ZoneInfo(zone)).isoformat(),
        "start": start.isoformat(timespec="minutes"),
        "end": end.isoformat(timespec="minutes"),
        "elapsed_minutes": int((end.timestamp() - start.timestamp()) / 60),
    }
