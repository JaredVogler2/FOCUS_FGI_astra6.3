"""Optional assignment preference. A touch is exposure to an exact SOI, never a qualification."""

from collections import defaultdict
from dataclasses import dataclass, replace

from model import goal
from verify import verify


@dataclass(frozen=True)
class Clock:
    transaction: str
    bemsid: str
    soi: str
    start: int
    end: int
    recorded: int
    status: str = "posted"


@dataclass(frozen=True)
class TouchPolicy:
    # Synthetic. Strictly below this threshold is critical. Other known float allows development.
    critical_minutes: int = 90
    pools: frozenset[str] = frozenset({"Structures", "Systems", "Interiors"})

    def __post_init__(self):
        if (
            type(self.critical_minutes) is not int
            or self.critical_minutes < 0
            or not self.pools
        ):
            raise ValueError("invalid experience policy")


class History:
    """As-of transaction revisions. Zero is valid only inside the supplied coverage."""

    def __init__(self, cutoff, clocks, employees, sois, policy=TouchPolicy()):
        self.cutoff = cutoff
        self.policy = policy
        self.employees = frozenset(employees)
        self.sois = frozenset(sois)
        latest, versions = {}, {}
        for row in clocks:
            if type(row.recorded) is not int:
                raise ValueError("labor recording time")
            if row.recorded > cutoff:
                continue
            if (
                not row.transaction
                or row.bemsid not in self.employees
                or row.soi not in self.sois
                or row.status not in ("posted", "void")
                or type(row.start) is not int
                or type(row.end) is not int
                or not row.start < row.end <= row.recorded
            ):
                raise ValueError("invalid labor transaction")
            if versions.setdefault((row.transaction, row.recorded), row) != row:
                raise ValueError("ambiguous labor revision")
            prior = latest.get(row.transaction)
            if prior and (row.soi, row.bemsid) != (prior.soi, prior.bemsid):
                raise ValueError("labor identity changed")
            if not prior or row.recorded > prior.recorded:
                latest[row.transaction] = row
        records = defaultdict(list)
        for row in latest.values():
            if row.status == "posted":
                records[row.bemsid, row.soi].append(row)
        self.records = {
            k: tuple(sorted(rows, key=lambda r: (r.end, r.transaction)))
            for k, rows in records.items()
        }

    def touches(self, bemsid, soi):
        if not bemsid or bemsid not in self.employees or soi not in self.sois:
            return None
        return len(self.records.get((bemsid, soi), ()))

    def summary(self):
        return [
            dict(
                bemsid=b,
                soi=k,
                touches=len(events),
                minutes=sum(e.end - e.start for e in events),
                last_end=events[-1].end,
            )
            for (b, k), events in sorted(self.records.items())
        ]


def free_slack(c, plan):
    """Continuous minutes to a fixed successor, station limit or the goal/release bound.
    A margin is a ranking signal only. It never authorizes moving a task.
    """
    booked = {b.key: b for b in plan.work}
    limits = {
        r.aircraft: max(
            goal(r, c.zone, c.rules[r.aircraft].clock), plan.finish[r.aircraft]
        )
        - c.rules[r.aircraft].lag
        for r in c.rows
        if plan.finish.get(r.aircraft) is not None
        and plan.penalties.get(r.aircraft) is not None
    }
    margin = {}
    for k, b in booked.items():
        j = c.jobs[k]
        end = b.start + j.minutes
        limit = limits.get(j.aircraft)
        if limit is not None and j.latest is not None:
            limit = min(limit, j.latest)
        margin[k] = None if limit is None else limit - end
    for row in c.rows:
        for child in row.open_jobs:
            j = c.jobs[child]
            for e in j.parents:
                k = e.parent
                if margin.get(k) is None:
                    continue
                if child not in booked:
                    margin[k] = None
                    continue
                parent = booked[k].start
                start = booked[child].start
                if e.kind == "SAME":
                    gap = 0
                elif e.kind == "OVERLAP":
                    gap = start - parent
                elif e.kind == "AFTER":
                    gap = start - parent - c.jobs[k].minutes
                else:
                    gap = (
                        start
                        + (j.minutes if e.kind[1] == "F" else 0)
                        - parent
                        - (c.jobs[k].minutes if e.kind[0] == "F" else 0)
                        - e.lag
                    )
                margin[k] = min(margin[k], gap)
    return margin


def verify_schedule_priority(c, original, preferred):
    """A different start, scope, release or penalty disqualifies any crew preference."""
    if (
        [(b.key, b.start) for b in original.work]
        != [(b.key, b.start) for b in preferred.work]
        or original.blocked != preferred.blocked
        or original.finish != preferred.finish
        or original.penalties != preferred.penalties
    ):
        raise ValueError("experience changed the schedule")
    lead = {s.start for s in c.slots if s.shift == c.slots[0].shift}
    if any(
        a.start not in lead and a.crew != b.crew
        for a, b in zip(original.work, preferred.work, strict=True)
    ):
        raise ValueError("experience changed a forecast assignment")
    verify(c, preferred)


def _eligible(p, job, role, start):
    if not p.bemsid or not job.team or p.pool != role or p.team != job.team:
        return False
    end = start + job.minutes
    if not p.valid_from <= start < end <= p.valid_until or job.requirements is None:
        return False
    return all(
        any(
            h.active and h.name in group and h.start <= start and end <= h.end
            for h in p.holdings
        )
        for group in job.requirements
    )


def prefer_crews(c, plan, history):
    """One deterministic pass of substitutions and same-slot swaps on the verified lead plan."""
    from planner import Ledger

    if history.cutoff != c.cutoff:
        raise ValueError("labor cutoff differs from plan")
    if not c.slots:
        return plan
    slots = [s for s in c.slots if s.shift == c.slots[0].shift]
    times = {s.start: s for s in slots}
    roster = slots[0].roster
    fixed = {b.key for b in c.locks}
    lead = {b.key: b for b in plan.work if b.start in times}
    working = {k: list(b.crew) for k, b in lead.items()}
    owners = {
        (b.start, x): (k, i) for k, b in lead.items() for i, x in enumerate(b.crew)
    }
    grouped = defaultdict(list)
    for k, b in lead.items():
        grouped[b.start].append(k)

    def allowed():
        # Replay all duties in this shift, including outside work, travel, activation and budgets.
        ledger = Ledger(roster)
        for slot in slots:
            try:
                ledger.begin(slot)
            except ValueError as exc:
                if str(exc) == "external duty":
                    return False
                raise
            for k in grouped[slot.start]:
                j = c.jobs[k]
                if not ledger.book(
                    j.aircraft,
                    j.minutes,
                    j.roles,
                    working[k],
                    requirements=j.requirements,
                    team=j.team,
                ):
                    return False
        return True

    def count(k, name):
        return history.touches(roster[name].bemsid, k)

    slack = free_slack(c, plan)
    modes = {}
    options = {}
    for k, b in lead.items():
        j = c.jobs[k]
        if k in fixed:
            mode = "Protected"
        elif not set(j.roles) <= history.policy.pools:
            mode = "Outside policy"
        elif slack[k] is None:
            mode = "Unknown slack"
        elif any(count(k, x) is None for x in b.crew):
            mode = "Unknown history"
        else:
            mode = (
                "Critical"
                if slack[k] < history.policy.critical_minutes
                else "Development"
            )
            for i, role in enumerate(j.roles):
                # Use only this shift's roster. Filter team and qualifications before looking up counts.
                options[k, i] = tuple(
                    name
                    for name, p in times[b.start].roster.items()
                    if _eligible(p, j, role, b.start) and count(k, name) is not None
                )
        modes[k] = mode

    # Earlier critical choices cannot be displaced in pursuit of development work.
    order = sorted(
        options,
        key=lambda seat: (
            modes[seat[0]] != "Critical",
            slack[seat[0]],
            lead[seat[0]].start,
            seat,
        ),
    )
    settled = set()
    for k, i in order:
        t = lead[k].start
        old = working[k][i]
        direction = 1 if modes[k] == "Critical" else -1
        trials = []
        for name in options[k, i]:
            if name in working[k]:
                continue
            gain = direction * (count(k, name) - count(k, old))
            if gain <= 0:
                continue
            partner = owners.get((t, name))
            benefit = gain
            if partner is not None:
                if (
                    partner not in options
                    or partner in settled
                    or old not in options[partner]
                ):
                    continue
                other = partner[0]
                delta = count(other, old) - count(other, name)
                if modes[other] == "Critical" and delta < 0:
                    continue
                if modes[other] == modes[k]:
                    benefit += direction * delta
                    if benefit <= 0:
                        continue
            trials.append(
                (
                    -benefit,
                    -gain,
                    partner is not None,
                    roster[name].bemsid,
                    name,
                    partner,
                )
            )
        for _, _, _, _, name, partner in sorted(trials):
            working[k][i] = name
            if partner is not None:
                working[partner[0]][partner[1]] = old
            if allowed():
                owners[t, name] = (k, i)
                if partner is not None:
                    owners[t, old] = partner
                else:
                    del owners[t, old]
                break
            working[k][i] = old
            if partner is not None:
                working[partner[0]][partner[1]] = name
        settled.add((k, i))

    choices = {
        k: dict(
            soi=k,
            slack_minutes=slack[k],
            threshold=history.policy.critical_minutes,
            mode=modes[k],
            before=b.crew,
            after=tuple(working[k]),
            changed=b.crew != tuple(working[k]),
            before_touches=[count(k, x) for x in b.crew],
            touches=[count(k, x) for x in working[k]],
            bemsids=[roster[x].bemsid for x in working[k]],
        )
        for k, b in lead.items()
    }
    proposed = replace(
        plan,
        work=[
            replace(b, crew=tuple(working[b.key])) if b.key in working else b
            for b in plan.work
        ],
        crew_choices=choices,
    )
    verify_schedule_priority(c, plan, proposed)
    return proposed
