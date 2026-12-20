"""Synthetic ETRAC change records and exact operation matching. No live connector."""

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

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


def materialize(records, index, cutoff):
    """Latest effective state known by the cut. A receipt is per impact, never per part."""
    lut = {loc: k for k, loc in index.items()}
    if len(lut) != len(index) or any(loc.soi != k for k, loc in index.items()):
        raise ValueError("ambiguous operation key")
    seen = set()
    winners = {}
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
        if rid not in winners or (at, observed) > winners[rid][:2]:
            winners[rid] = (at, observed, r, lut[loc])
    rows = []
    for rid, (at, observed, r, k) in sorted(winners.items()):
        need = minute(r["need_at"]) if r["need_at"] else None
        ecd = minute(r["ecd"]) if r["ecd"] else None
        active = r["status"] in {"open", "reopened"}
        rows.append(
            dict(
                id=rid,
                etrac_id=rid,
                part_number=r["part_number"],
                name=r["part_name"],
                line_number=r["line_number"],
                soi=r["soi"],
                job=k,
                status=r["status"],
                active=active,
                recorded_at=stamp(observed),
                effective_at=stamp(at),
                need=stamp(need) if need is not None else None,
                late=round(max(0, cutoff - need) / 60, 1)
                if active and need is not None
                else None,
                ecd=stamp(ecd) if ecd is not None else None,
                eta=stamp(ecd) if ecd is not None else None,
                ecd_state=("Received" if r["status"] == "received" else "Removed")
                if not active
                else "Unknown"
                if ecd is None
                else "Past ECD"
                if ecd < cutoff
                else "Due now"
                if ecd == cutoff
                else "Expected",
            )
        )
    return rows


def current(cutoff):
    return materialize(read_feed(), demo_index(), cutoff)
