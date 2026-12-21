"""Exact enumeration over discrete starts and named crew tuples for small cases.

No priority list or scheduling decoder. Every surviving full assignment is sent
to the existing independent verifier, including transfer, activation, all edges,
hard locks and pricing. Large neighborhoods are explicitly bounded.
"""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from itertools import product
from time import perf_counter

from fleet_cost import better, known_subtotal
from model import Booking, Plan, admit, eligible
from planner import outcomes
from verify import verify


@dataclass(frozen=True)
class Result:
    status: str
    plan: Plan | None
    nodes: int
    feasible: int
    lower_bound: int | None
    covered_bound: int | None
    seconds: float


def forced(c, jobs):
    held = {r.aircraft for r in c.rows if r.active_constraints}
    blocked = {}
    for k, j in jobs.items():
        if j.hold or j.aircraft in held:
            blocked[k] = "hold"
        elif j.requirements is None:
            blocked[k] = "unknown certification requirements"
        elif any(part not in c.receipts for part in j.parts):
            blocked[k] = "parts"
        elif any(
            e.parent not in jobs and e.parent not in c.completed for e in j.parents
        ):
            blocked[k] = "external or missing predecessor"
    # Propagate each missing prerequisite once, including very long chains.
    children = defaultdict(list)
    if blocked:
        for k, j in jobs.items():
            for edge in j.parents:
                children[edge.parent].append(k)
    pending = deque(blocked)
    while pending:
        for child in children[pending.popleft()]:
            if child not in blocked:
                blocked[child] = "unresolved dependency or cycle"
                pending.append(child)
    return blocked


def candidate(c, work, blocked):
    work = sorted(work, key=lambda b: (b.start, b.key))
    ends = {b.key: b.start + c.jobs[b.key].minutes for b in work}
    return Plan(
        work,
        dict(blocked),
        *outcomes(c, ends),
        inspection_revision=c.inspections.revision if c.inspections else None,
    )


def qualified(person, role, j, start):
    end = start + j.minutes
    if (
        person.pool != role
        or person.team != j.team
        or (j.team is None) != (person.bemsid is None)
    ):
        return False
    if (
        not person.valid_from <= start < end <= person.valid_until
        or j.requirements is None
    ):
        return False
    valid = {
        h.name
        for h in person.holdings
        if h.active and h.start <= start and h.end >= end
    }
    return all(valid.intersection(g) for g in j.requirements)


def domains(c, k, slots, occupied, used, people):
    j = c.jobs[k]
    for s in slots:
        if (
            j.aircraft not in s.allowed
            or s.start < j.earliest
            or s.start + j.minutes > s.end
            or j.latest is not None
            and s.start + j.minutes > j.latest
            or s.last_start is not None
            and s.start > s.last_start
            or j.tool
            and used[s.start, j.tool] >= s.tools.get(j.tool, 0)
            or c.inspections
            and k in c.inspections.deferred
            and s.shift == c.slots[0].shift
        ):
            continue
        choices = [
            [
                n
                for n, p in s.roster.items()
                if (s.start, n) not in occupied
                and (people is None or n in people)
                and qualified(p, role, j, s.start)
            ]
            for role in j.roles
        ]
        for crew in product(*choices):
            if len(set(crew)) == len(crew):
                yield Booking(k, s.start, crew)


def exact(
    c,
    *,
    incumbent=None,
    free=None,
    starts=None,
    people=None,
    node_limit=2_000_000,
    deadline=None,
):
    """Prove the best objective with every non-forced job placed, or a fixed neighborhood.

    A restricted result is never a fleet optimality certificate. The unrestricted
    oracle does not declare an economically favorable aircraft omission feasible.
    """
    begin = perf_counter()
    admit(c)
    jobs = eligible(c)
    local = free is not None
    if (local and incumbent is None) or (
        not local and (starts is not None or people is not None)
    ):
        raise ValueError(
            "Restricted enumeration needs an incumbent and explicit free set"
        )
    if type(node_limit) is not int or node_limit < 1:
        raise ValueError("Invalid enumeration limit")
    if incumbent is not None:
        verify(c, incumbent)
    fixed = {b.key: b for b in c.locks}
    if local:
        varying = set(free) - fixed.keys()
        if not varying <= ({b.key for b in incumbent.work}):
            raise ValueError("Cannot silently add or drop an operation")
        fixed.update((b.key, b) for b in incumbent.work if b.key not in varying)
        blocked = incumbent.blocked
    else:
        blocked = forced(c, jobs)
        varying = jobs.keys() - fixed.keys() - blocked.keys()
        if incumbent is not None and incumbent.blocked != blocked:
            raise ValueError("Unproved omission in unrestricted incumbent")
    best = incumbent
    nodes = feasible = 0
    selected = list(fixed.values())
    slots = tuple(s for s in c.slots if starts is None or s.start in starts)
    occupied = {(s.start, n) for s in c.slots for n, _ in s.external}
    occupied.update((b.start, n) for b in selected for n in b.crew)
    used = Counter(
        (b.start, c.jobs[b.key].tool)
        for b in selected
        if b.key in jobs and c.jobs[b.key].tool
    )
    limits = {s.start: s.tools for s in slots}

    def stop():
        return (
            nodes >= node_limit or deadline is not None and perf_counter() >= deadline
        )

    interrupted = False

    def result():
        full = best is not None and best.total is not None
        if interrupted:
            status = "LIMIT"
        elif local:
            status = "NEIGHBORHOOD_EXHAUSTED"
        elif best is None:
            status = "INFEASIBLE_REQUIRED"
        elif full:
            status = "OPTIMAL"
        else:
            status = "EXHAUSTED_WITH_UNKNOWNS"
        lower = None
        covered = None
        if not local and best is not None:
            if full:
                lower = 0 if interrupted else best.total
            if not interrupted:
                covered = known_subtotal(best)
        return Result(
            status, best, nodes, feasible, lower, covered, perf_counter() - begin
        )

    if not fixed.keys() <= jobs.keys() or fixed.keys() & blocked.keys():
        return result()
    choices = {}
    for k in sorted(varying):
        choices[k] = []
        for b in domains(c, k, slots, occupied, used, people):
            nodes += 1
            if stop():
                interrupted = True
                return result()
            choices[k].append(b)
    order = sorted(choices, key=lambda k: (len(choices[k]), k))

    def visit(i):
        nonlocal best, nodes, feasible, interrupted
        if stop():
            interrupted = True
            return
        if i == len(order):
            proposal = candidate(c, selected, blocked)
            try:
                verify(c, proposal)
            except ValueError:
                return
            feasible += 1
            if best is None or better(best, proposal):
                best = proposal
            return
        key = order[i]
        tool = jobs[key].tool
        for b in choices[key]:
            nodes += 1
            if stop():
                interrupted = True
                return
            seats = [(b.start, n) for n in b.crew]
            if any(x in occupied for x in seats) or (
                tool and used[b.start, tool] >= limits[b.start].get(tool, 0)
            ):
                continue
            occupied.update(seats)
            used[b.start, tool] += 1
            selected.append(b)
            visit(i + 1)
            selected.pop()
            used[b.start, tool] -= 1
            occupied.difference_update(seats)
            if interrupted:
                return

    visit(0)
    return result()


def report():
    from fleet_baseline import baseline
    from fleet_cases import six_aircraft, reversal, interlocked

    for label, c in (
        ("six", six_aircraft()),
        ("forward", reversal()),
        ("reversed", reversal(True)),
        ("shared", interlocked()),
        ("held", interlocked(blocked=True)),
    ):
        reference = baseline(c)
        r = exact(c)
        yield dict(
            fixture=label,
            baseline=reference.total,
            status=r.status,
            feasible=r.feasible,
            lower_bound=r.lower_bound,
            covered_bound=r.covered_bound,
            penalty=r.plan.total,
            by_aircraft=r.plan.penalties,
            sequence=[b.key for b in r.plan.work],
            gap_units=None
            if r.lower_bound is None
            else reference.total - r.lower_bound,
        )


if __name__ == "__main__":
    import json

    print(json.dumps(list(report()), indent=2))
