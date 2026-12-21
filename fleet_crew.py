"""Secondary, task-specific crew preferences. No inference from tenure or touches.

Hard lead or mentor coverage is a dedicated authorized role in the normalized
roster. Such seats stay fixed. The preference can change only a current-shift
name, never a start, scope, staffing level, release, price or future booking.
"""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace

from experience import _eligible, verify_schedule_priority
from fleet_exchange import assignment
from fleet_slack import Duties, Margin, margins
from verify import verify


@dataclass(frozen=True)
class Approval:
    bemsid: str
    task: str
    role: str
    level: int
    effective: int
    expires: int
    recorded: int
    approved: bool = True


class Evidence:
    """A trusted synthetic task-family crosswalk and as-of approval records.

    By default the evidence task must be the exact SOI. A supplied task-family
    mapping must itself come from an approved assessment source.
    """

    def __init__(self, cutoff, records, *, families=None):
        self.cutoff = cutoff
        self.families = {} if families is None else dict(families)
        self.latest = {}
        versions = {}
        for r in records:
            if not isinstance(r, Approval) or type(r.recorded) is not int:
                raise ValueError("Expected a task approval")
            if r.recorded > cutoff:
                continue
            if (
                not all(
                    isinstance(x, str) and x.strip() for x in (r.bemsid, r.task, r.role)
                )
                or not all(type(x) is int for x in (r.effective, r.expires, r.level))
                or r.level < 0
                or r.expires <= r.effective
                or type(r.approved) is not bool
            ):
                raise ValueError("Invalid task approval")
            if r.effective > cutoff:
                continue
            key = (r.bemsid, r.task, r.role)
            version = (r.effective, r.recorded)
            if versions.setdefault((key, version), r) != r:
                raise ValueError("Conflicting assessment")
            old = self.latest.get(key)
            if not old or version > (old.effective, old.recorded):
                self.latest[key] = r

    def score(self, person, soi, role, end):
        task = self.families.get(soi, soi)
        r = self.latest.get((person.bemsid, task, role))
        if r and r.approved and r.expires >= end:
            return r.level
        return None


@dataclass(frozen=True)
class CrewPolicy:
    training_minutes: int
    roles: frozenset[str] = frozenset({"work"})
    enabled: bool = True

    def __post_init__(self):
        if (
            type(self.training_minutes) is not int
            or self.training_minutes <= 0
            or type(self.enabled) is not bool
            or not self.roles
            or not all(
                isinstance(x, str) and x.strip() and x.lower() not in ("lead", "mentor")
                for x in self.roles
            )
        ):
            raise ValueError(
                "Configure a positive training margin and eligible non-lead roles"
            )


def kind(margin, policy):
    if margin.minutes is None:
        return "unknown"
    return "development" if margin.minutes >= policy.training_minutes else "critical"


def inspect_seats(c, plan, evidence, policy, slack):
    fixed = {b.key for b in c.locks}
    slots = {s.start: s for s in c.slots if s.shift == c.slots[0].shift}
    rows = {}
    choices = {}
    for b in plan.work:
        if b.start not in slots:
            continue
        j = c.jobs[b.key]
        s = slots[b.start]
        m = slack.get(b.key, Margin(None))
        for i, (role, name) in enumerate(zip(j.roles, b.crew)):
            seat = (b.key, i)
            reason = None
            mode = kind(m, policy)
            levels = {}
            if not policy.enabled:
                reason = "disabled"
            elif b.key in fixed:
                reason = "protected"
            elif role.lower() in ("lead", "mentor"):
                reason = "required lead or mentor"
            elif role not in policy.roles or not c.is_operation(b.key):
                reason = "outside configured roles"
            elif mode == "unknown":
                reason = "unknown slack"
            else:
                for n, p in s.roster.items():
                    if _eligible(p, j, role, b.start):
                        x = evidence.score(p, b.key, role, b.start + j.minutes)
                        if x is not None:
                            levels[n] = x
                if name not in levels:
                    reason = "missing approved assessment"
                elif len(set(levels.values())) < 2:
                    reason = "no distinct assessed alternative"
            target = None
            if reason is None:
                target = (max if mode == "critical" else min)(levels.values())
                choices[seat] = levels
            rows[seat] = dict(
                soi=b.key,
                position=i,
                role=role,
                start=b.start,
                mode=mode,
                before=name,
                after=name,
                bemsid=s.roster[name].bemsid,
                original=levels.get(name),
                assigned=levels.get(name),
                target=target,
                reason=reason,
            )
    return rows, choices


def match(duties, slot, c, role, rows, options, seats):
    """Exact assignment for one pool and slot, all other duties held fixed.

    Dummy seats model idleness. Reserving a minimum number of inactive names
    for dummy seats enforces the whole-shift activation ceiling exactly.
    """
    t = slot.start
    roster = slot.roster
    flexible = {rows[x]["before"] for x in seats}
    names = sorted(
        n
        for n, p in roster.items()
        if p.pool == role and (n in flexible or (t, n) not in duties.owner)
    )
    inactive = {
        n for n in names if not (duties.spans.get((slot.shift, n), {}).keys() - {t})
    }
    permanent = duties.active[slot.shift, role] - len(inactive & flexible)
    reserved = max(0, len(inactive) - (duties.capacity[slot.shift][role] - permanent))
    if reserved > len(names) - len(seats):
        raise ValueError("No feasible current crew assignment")
    # First maximize critical coverage. Any full point outranks all development
    # gains. A final unit breaks ties in favor of the existing assignment.
    weight = 1 + sum(max(options[x].values()) for x in seats)
    matrix = []
    for x in seats:
        d = rows[x]
        critical = d["mode"] == "critical"
        sign = 1 if critical else -1
        cost = []
        reachable = False
        for n in names:
            score = options[x].get(n)
            if (
                score is None
                or (score - d["original"]) * sign < 0
                or not duties.possible(n, slot, t, c.jobs[x[0]])
            ):
                cost.append(None)
                continue
            if score == d["target"]:
                reachable = True
            distance = (d["target"] - score) * sign
            cost.append(
                distance * (weight if critical else 1) * (len(seats) + 1)
                + (n != d["before"])
            )
        if not reachable:
            d["reason"] = "preferred crew unavailable, fixed or duty limited"
        matrix.append(cost)
    can_idle = {n for n in names if duties.possible(n, slot, t)}
    for i in range(len(names) - len(seats)):
        matrix.append(
            [
                0 if n in can_idle and (i >= reserved or n in inactive) else None
                for n in names
            ]
        )
    # A forbidden edge is more expensive than every allowed edge combined.
    stop = 1 + sum(max(v for v in row if v is not None) for row in matrix)
    cols, _ = assignment(
        [[stop if item is None else item for item in row] for row in matrix]
    )
    if any(matrix[i][j] is None for i, j in enumerate(cols)):
        raise ValueError("No feasible crew matching")
    return {seat: names[j] for seat, j in zip(seats, cols)}


def assign(c, p, rows, options, retain):
    grouped = defaultdict(list)
    for x in options:
        if x[0] not in retain:
            grouped[rows[x]["start"], rows[x]["role"]].append(x)
    current = p
    for slot in c.slots:
        if slot.shift != c.slots[0].shift:
            break
        duties = Duties(c, current, first_only=True)
        updates = {}
        for (start, role), seats in sorted(grouped.items()):
            if start == slot.start:
                updates.update(
                    match(duties, slot, c, role, rows, options, sorted(seats))
                )
        if updates:
            current = replace(
                current,
                work=[
                    replace(
                        b,
                        crew=tuple(
                            updates.get((b.key, i), n) for i, n in enumerate(b.crew)
                        ),
                    )
                    if b.start == slot.start
                    else b
                    for b in current.work
                ],
            )
    return current


def prefer(c, p, evidence, policy):
    """Optimize approved exposure only on ties. Keep the verified schedule immutable."""
    verify(c, p)
    if not isinstance(evidence, Evidence) or evidence.cutoff != c.cutoff:
        raise ValueError("Expected cutoff-matched approved task evidence")
    starts = {s.start for s in c.slots if s.shift == c.slots[0].shift}
    lead = {b.key: b for b in p.work if b.start in starts}
    slack = margins(c, p, lead)
    retain = set()
    for attempt in range(4):
        rows, options = inspect_seats(c, p, evidence, policy, slack)
        if attempt == 3:
            retain.update(lead)
        current = assign(c, p, rows, options, retain)
        verify_schedule_priority(c, p, current)
        final = slack if current.work == p.work else margins(c, current, lead)
        now = {b.key: b for b in current.work if b.start in starts}
        changed = {
            k
            for k in lead
            if now[k] != lead[k] and kind(slack[k], policy) != kind(final[k], policy)
        }
        if not changed:
            break
        # A training assignment may not invalidate its own slack certificate.
        retain.update(changed)
    # Score against the final verified physical opportunities, including unchanged seats.
    evaluated, levels = inspect_seats(c, p, evidence, policy, final)
    decisions = {}
    for key, b in lead.items():
        seats = []
        for i, name in enumerate(now[key].crew):
            x = (key, i)
            d = evaluated[x]
            if x in levels:
                d["after"] = name
                d["bemsid"] = c.slots[0].roster[name].bemsid
                d["assigned"] = levels[x][name]
                d["satisfied"] = d["assigned"] == d["target"]
                if d["satisfied"]:
                    d["reason"] = "target met"
                elif key in retain or d["mode"] != rows[x]["mode"]:
                    d["reason"] = "preserve verified slack"
                else:
                    d["reason"] = (
                        rows[x]["reason"] or "competing assignments or activation limit"
                    )
            else:
                d["satisfied"] = None
            seats.append(d)
        decisions[key] = dict(
            slack_minutes=final[key].minutes,
            witness=asdict(final[key].witness) if final[key].witness else None,
            training_minutes=policy.training_minutes,
            seats=seats,
        )
    return replace(current, crew_choices=decisions)


def metrics(plan):
    all_seats = [d for row in plan.crew_choices.values() for d in row["seats"]]
    modes = {}
    for name in ("critical", "development"):
        seats = [
            d for d in all_seats if d["mode"] == name and d["satisfied"] is not None
        ]
        modes[name] = dict(
            opportunities=len(seats),
            satisfied=sum(d["satisfied"] for d in seats),
            before=sum(d["original"] == d["target"] for d in seats),
            changed=sum(d["before"] != d["after"] for d in seats),
        )
    return dict(
        seats=len(all_seats),
        **modes,
        skipped=dict(Counter(d["reason"] for d in all_seats if d["satisfied"] is None)),
        unmet=dict(Counter(d["reason"] for d in all_seats if d["satisfied"] is False)),
    )
