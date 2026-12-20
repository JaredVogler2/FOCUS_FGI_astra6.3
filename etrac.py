"""Synthetic ETRAC change records and exact operation matching. No live connector."""

import csv
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

FEED = Path(__file__).with_name("fixtures") / "synthetic_etrac.csv"


@dataclass(frozen=True)
class Operation:
    line_number: str
    soi: str


def minute(value):
    t = datetime.fromisoformat(value)
    if t.utcoffset() is None or t.second or t.microsecond:
        raise ValueError("ETRAC times require timezone and minute precision")
    return int(t.timestamp() // 60)


def stamp(t):
    return datetime.fromtimestamp(t * 60, timezone.utc).isoformat(timespec="minutes")


def demo_index():
    # The Shop Order Identifier (SOI) is the job ID itself.
    jobs = {
        f"WO-{4100 + 20 * i + n}": f"{201 + i:04}" for i in range(12) for n in range(12)
    }
    jobs["WO-4340"] = "0201"
    return {soi: Operation(line, soi) for soi, line in jobs.items()}


def read_feed():
    with FEED.open(encoding="utf-8", newline="") as f:
        return tuple(csv.DictReader(f))


def estimate(value, cutoff, zone):
    """Keep a calendar-date ECD at day precision. It implies no receipt or arrival time."""
    if not value:
        return None, "Unknown"
    if len(value) == 10:
        expected = date.fromisoformat(value)
        today = datetime.fromtimestamp(cutoff * 60, ZoneInfo(zone)).date()
        state = (
            "Due today"
            if expected == today
            else "Past ECD"
            if expected < today
            else "Expected"
        )
        return expected.isoformat(), state
    expected = minute(value)
    state = (
        "Due now"
        if expected == cutoff
        else "Past ECD"
        if expected < cutoff
        else "Expected"
    )
    return stamp(expected), state


def materialize(records, index, cutoff, *, zone="UTC", history=False):
    """Latest effective state known by the cut. A receipt is per impact, never per part."""
    lut = {loc: k for k, loc in index.items()}
    if len(lut) != len(index) or any(loc.soi != k for k, loc in index.items()):
        raise ValueError("ambiguous operation key")
    seen = set()
    revisions = {}
    identities = {}
    for r in records:
        observed = minute(r["recorded_at"])
        if observed > cutoff:
            continue
        at = minute(r["effective_at"])
        if at > cutoff:
            continue
        rid = r["etrac_id"]
        loc = Operation(r["line_number"], r["soi"])
        if loc not in lut or not all(
            (rid, loc.line_number, loc.soi, r["part_number"], r["part_name"])
        ):
            raise ValueError("unresolved ETRAC line / SOI / part")
        key = loc, r["part_number"]
        if identities.setdefault(rid, key) != key:
            raise ValueError("ETRAC identity changed")
        if (rid, at, observed) in seen:
            raise ValueError("ambiguous ETRAC revision")
        seen.add((rid, at, observed))
        if r["status"] not in {"open", "received", "reopened", "removed"}:
            raise ValueError("unknown ETRAC status")
        revisions.setdefault(rid, []).append((at, observed, r))
    rows = []
    for rid, entries in sorted(revisions.items()):
        entries.sort(key=lambda t: t[:2])
        at, observed, r = entries[-1]
        need = minute(r["need_at"]) if r["need_at"] else None
        ecd, state = estimate(r["ecd"], cutoff, zone)
        active = r["status"] in {"open", "reopened"}
        row = dict(
            id=rid,
            etrac_id=rid,
            part_number=r["part_number"],
            name=r["part_name"],
            line_number=r["line_number"],
            soi=r["soi"],
            job=r["soi"],
            status=r["status"],
            active=active,
            recorded_at=stamp(observed),
            effective_at=stamp(at),
            need=stamp(need) if need is not None else None,
            late=round(max(0, cutoff - need) / 60, 1)
            if active and need is not None
            else None,
            ecd=ecd,
            eta=ecd,  # Legacy read alias only.
            ecd_state=state if active else r["status"].capitalize(),
        )
        if history:
            row["history"] = [
                dict(
                    effective_at=stamp(t),
                    recorded_at=stamp(o),
                    status=event["status"],
                    ecd=estimate(event["ecd"], cutoff, zone)[0],
                )
                for t, o, event in entries
            ]
        rows.append(row)
    return rows


def current(cutoff, *, history=False):
    return materialize(read_feed(), demo_index(), cutoff, history=history)
