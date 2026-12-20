"""Optional matched synthetic labor-clock workload for the reference benchmark."""

import json
from collections import Counter
from dataclasses import replace

from experience import Clock, History, TouchPolicy
from model import Holding
from workload import BASE, Calendar, digest, encode


def capture_labor(root, size, calendar=Calendar.CONTROL):
    """Fixed synthetic transactions before the first cutoff. No plan used to choose history."""
    events = []
    used = Counter()
    for i in range(size):
        a = i % 30
        n = i // 30
        if n % 20 == 19 or (n // 10 + n % 10 + a) % 4:
            continue
        key = f"A{a:02}-{n:04}"
        seat = 1 + (a * 17 + n * 7) % (calendar.mechanics - 1)
        for shift in range(calendar.rotations):
            employee = "SIM-" + calendar.person(shift, seat)
            for _ in range(1 + n % 3):
                start = BASE - 2840 + used[employee] * 6
                used[employee] += 1
                if start + 5 > BASE:
                    raise ValueError("synthetic clock overlaps next shift")
                events.append(
                    [f"SIM-T{len(events)}", employee, key, start, start + 5, start + 5]
                )
    payload = encode(events)
    (root / "labor.json").write_bytes(payload)
    return digest(payload)


def load_labor(root, c, expected_hash):
    payload = (root / "labor.json").read_bytes()
    if digest(payload) != expected_hash:
        raise ValueError("labor source hash")
    # The two reference pools are the two assigned teams. Keep explicit synthetic task credentials.
    rosters = {}
    for s in c.slots:
        if s.shift not in rosters:
            rosters[s.shift] = {
                k: replace(
                    p,
                    bemsid="SIM-" + k,
                    team=p.pool,
                    holdings=p.holdings
                    if p.pool == "qa"
                    else (Holding("fit", c.cutoff, c.cutoff + 160 * 720),),
                )
                for k, p in s.roster.items()
            }
    c = replace(
        c,
        slots=tuple(replace(s, roster=rosters[s.shift]) for s in c.slots),
        jobs={
            k: replace(
                j,
                team=j.roles[0],
                requirements=(("fit",),) if j.requirements == () else j.requirements,
            )
            for k, j in c.jobs.items()
        },
    )
    return c, History(
        c.cutoff,
        (Clock(*x) for x in json.loads(payload)),
        {p.bemsid for roster in rosters.values() for p in roster.values()},
        c.jobs,
        TouchPolicy(90, frozenset({"work"})),
    )


def evidence(h, p, checksum):
    changes = [row for row in p.crew_choices.values() if row["changed"]]
    return dict(
        labor=checksum,
        threshold=h.policy.critical_minutes,
        transactions=sum(len(r) for r in h.records.values()),
        changed=len(changes),
        critical=sum(row["mode"] == "Critical" for row in changes),
        development=sum(row["mode"] == "Development" for row in changes),
        preferences=digest(encode(p.crew_choices)),
        unchanged_schedule=True,
    )
