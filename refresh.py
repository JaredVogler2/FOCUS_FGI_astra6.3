"""Local content-addressed pull with conservative per-aircraft invalidation."""

import json
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fgi_scope import Event, evaluate
from workload import Calendar, assemble, digest, encode, normalize


class InvalidCache(Exception):
    pass


@dataclass(frozen=True)
class Entry:
    raw: bytes
    row: object
    anchors: tuple
    day: int
    through: int


def seal(entry):
    r = entry.row
    return digest(
        encode(
            [
                digest(entry.raw),
                r.aircraft,
                str(r.scheduled_date),
                str(r.first_scheduled_date),
                r.open_jobs,
                r.active_constraints,
                r.status,
                entry.anchors,
                entry.day,
                entry.through,
            ]
        )
    )


class Store:
    def __init__(self, calendar=Calendar.CONTROL, *, zone="UTC"):
        self.calendar = calendar
        self.zone = zone
        self.entries = {}
        self.seals = {}

    def pull(self, root, scene, mode, locks=()):
        cut, manifest = json.loads((root / scene).read_bytes())
        # Eligibility is a site-day fact. A UTC-midnight transition or the
        # night shift's reporting label is not a substitute for local midnight.
        day = datetime.fromtimestamp(cut * 60, ZoneInfo(self.zone)).date().toordinal()
        if set(manifest) != {f"A{i:02}" for i in range(30)}:
            raise ValueError("incomplete manifest")
        new, jobs, completed, rows, seen = {}, {}, {}, [], set()
        fetched = reused = 0
        for a, sha in sorted(manifest.items()):
            entry = None if mode == "full" else self.entries.get(a)
            if entry and seal(entry) != self.seals.get(a):
                raise InvalidCache(a)
            if entry and digest(entry.raw) == sha:
                raw = entry.raw
            else:
                entry = None
                raw = (root / sha).read_bytes()
                fetched += 1
                if digest(raw) != sha:
                    raise ValueError("source hash")
            batch, events = normalize(a, raw)
            if jobs.keys() & batch.keys():
                raise ValueError("cross-aircraft collision")
            jobs.update(batch)
            for at, seq, _, _ in events:
                if at <= cut:
                    if (at, seq) in seen:
                        raise ValueError("ambiguous event ordering")
                    seen.add((at, seq))
            if (
                mode == "reuse"
                and entry
                and entry.day == day
                and entry.through <= cut
                and not any(entry.through < t <= cut for t, *_ in events)
            ):
                reused += 1
            else:

                def utc(t):
                    return datetime.fromtimestamp(t * 60, timezone.utc)

                history = [Event(utc(t), seq, a, kind, v) for t, seq, kind, v in events]
                (row,) = evaluate(history, utc(cut), self.zone)
                anchors = {}
                for t, seq, kind, k in sorted(events):
                    if t > cut:
                        break
                    if kind == "complete_job":
                        anchors[k] = (t - batch[k].minutes, t)
                    elif kind == "open_job":
                        anchors.pop(k, None)
                entry = Entry(raw, row, tuple(anchors.items()), day, cut)
            new[a] = entry
            rows.append(entry.row)
            completed.update(entry.anchors)
        self.entries = new
        self.seals = {a: seal(e) for a, e in new.items()}
        return (
            replace(
                assemble(cut, tuple(rows), jobs, completed, locks, self.calendar),
                zone=self.zone,
            ),
            fetched,
            reused,
        )
