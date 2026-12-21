"""Post-hoc negative trial on development only.

Advance a whole group of terminal jobs by one slot, bringing forward
zero-lag prerequisites as necessary. Swap only intact resource bundles
with compatible donors that can move without delaying another finish.
Greedy matching is incomplete. Never used to authorize a shift.
"""

from collections import Counter, defaultdict
from dataclasses import asdict
from fleet_dispatch import remaining
from fleet_oracle import candidate
from fleet_cost import compare, better
from model import Booking
from verify import verify


def compress(c, p, deadline=None):
    from time import perf_counter

    verify(c, p)
    start = perf_counter()
    booked = {b.key: b for b in p.work}
    # Each proposed job adopts its counterpart's entire resource bundle.
    slots = {s.start: s for s in c.slots}
    prev = {b.start: a.start for a, b in zip(c.slots, c.slots[1:])}
    releases = {
        a: t - c.rules[a].lag for a, t in p.finish.items() if p.penalties[a] is not None
    }
    known = set(releases)
    outside = {(s.shift, n) for s in c.slots for n, a in s.external}
    hours = defaultdict(int)
    safe = {(s.shift, n): p.budget + 15 for s in c.slots for n, p in s.roster.items()}
    for b in p.work:
        slot = slots[b.start]
        j = c.jobs[b.key]
        for n in b.crew:
            hours[slot.shift, n] += j.minutes + 15
            if b.start + j.minutes + 15 > slot.end:
                outside.add((slot.shift, n))
    unsafe = outside | {person for person, n in hours.items() if n > safe[person]}
    fixed = {b.key for b in c.locks}
    fixed.update(c.inspections.activities if c.inspections else ())
    if c.inspections:
        fixed.update(c.inspections.balances)
    buckets = defaultdict(list)
    children = defaultdict(list)
    ends = {}
    plane = defaultdict(list)
    jobs = c.jobs
    reason = Counter()
    for b in p.work:
        k = b.key
        j = jobs[k]
        s = slots[b.start]
        plane[j.aircraft].append(k)
        ends[k] = b.start + j.minutes
        if j.aircraft not in known or any((s.shift, n) in unsafe for n in b.crew):
            fixed.add(k)
        for e in j.parents:
            children[e.parent].append(k)
            if e.kind not in ("FS", "AFTER") or e.lag:
                fixed.update((k, e.parent))
        buckets[(b.start, j.minutes, j.roles, j.team, j.tool, j.requirements)].append(k)
    plans = []
    for a, release in sorted(releases.items(), key=lambda x: x[1]):
        remaining(deadline)
        latest = [k for k in plane[a] if ends[k] == release]
        move = {}
        queue = latest[:]
        bad = False
        while queue:
            k = queue.pop()
            if k in move:
                continue
            j = jobs[k]
            b = booked[k]
            t = prev.get(b.start)
            if (
                k in fixed
                or t is None
                or t < j.earliest
                or j.aircraft not in slots[t].allowed
                or j.aircraft != a
            ):
                bad = True
                break
            move[k] = t
            for e in j.parents:
                if e.parent in booked:
                    if ends[e.parent] > t:
                        queue.append(e.parent)
                elif e.parent not in c.completed or c.completed[e.parent][1] > t:
                    bad = True
                    break
        if bad:
            reason["fixed or too early"] += 1
            continue
        swaps = {}
        avoid = set(move)
        for k in move:
            avoid.update(children[k])
            avoid.update(e.parent for e in jobs[k].parents)
        for k in sorted(move, key=move.get):
            j = jobs[k]
            b = booked[k]
            t = move[k]
            for q in buckets[(t, j.minutes, j.roles, j.team, j.tool, j.requirements)]:
                if q in avoid or q in fixed:
                    continue
                h = jobs[q]
                if (
                    h.aircraft not in slots[b.start].allowed
                    or h.latest is not None
                    and h.latest < ends[k]
                    or releases[h.aircraft] < ends[k]
                    or (h.aircraft == a and ends[k] >= release)
                ):
                    continue
                if any(booked[child].start < ends[k] for child in children[q]):
                    continue
                swaps[k] = q
                avoid.add(q)
                avoid.update(children[q])
                avoid.update(e.parent for e in h.parents)
                break
            else:
                bad = True
                reason["no donor"] += 1
                break
        if bad:
            continue
        for k, q in swaps.items():
            b, d = booked[k], booked[q]
            booked[k] = Booking(k, d.start, d.crew)
            booked[q] = Booking(q, b.start, b.crew)
            ends[q], ends[k] = ends[k], ends[q]
            fixed.update((k, q))
            fixed.update(e.parent for e in jobs[q].parents)
            fixed.update(children[q])
        releases[a] = max(ends[k] for k in plane[a])
        plans.append((a, len(swaps), release - releases[a]))
    elapsed = perf_counter() - start
    if not plans:
        return p, reason, plans, elapsed
    test = candidate(c, booked.values(), p.blocked)
    verify(c, test)
    return (test if better(p, test) else p), reason, plans, elapsed


if __name__ == "__main__":
    from fleet_source import CAL, ZONE
    from fleet_intake import read
    import sys
    import json
    from refresh import Store
    from benchmark import restore
    from pathlib import Path

    home = Path("results/fleet-dev")
    doc = json.loads((home / "settings.json").read_bytes())
    for scene in sys.argv[1:]:
        if scene not in ("initial", "busy", "removal"):
            raise ValueError("Choose a development screening case")
        sample = read(
            home / "source", Store(CAL, zone=ZONE), scene, doc["source"], "full"
        )
        c = sample.case
        plan = restore((home / scene / "search" / "forecast.json").read_bytes())
        for i in range(4):
            result, reason, plans, elapsed = compress(c, plan)
            print(
                json.dumps(
                    dict(
                        scene=scene,
                        round=i,
                        rejected=reason,
                        groups=plans,
                        proposal_s=round(elapsed, 5),
                        change=asdict(compare(plan, result)),
                    ),
                    sort_keys=True,
                ),
                flush=True,
            )
            if result is plan:
                break
            plan = result
