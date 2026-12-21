"""Solve until covered, or report exactly why a through-completion plan is absent.

A later date may add cost. It never removes a required SOI. Calendar extension
is append-only and source supplied, including every roster and authorization.
Only the simulation has an explicit recurring roster.
"""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, replace
from graphlib import CycleError, TopologicalSorter
from time import perf_counter

from fleet_cost import better, known_subtotal, priced
from fleet_crew import prefer
from fleet_cycle import CREW, POLICY, verify_development
from fleet_intake import require
from fleet_oracle import exact, forced
from fleet_search import Solution, Trial, optimize
from forward_projection import Checked, Projection, check, project, site_windows
from model import admit, eligible


@dataclass(frozen=True)
class Attempt:
    slots: int
    last_end: int | None
    status: str
    remaining: int
    retryable: int


@dataclass(frozen=True)
class Outcome:
    economic: Solution
    checked: Checked
    attempts: tuple[Attempt, ...]
    conclusion: str
    opportunities: int
    incumbent_at: float
    solved_at: float
    crew_at: float

    @property
    def publishable(self):
        return self.checked.complete and self.conclusion == "COMPLETE"


def append(view, extra):
    """Only new, later shifts. Never replace an earlier constraint or qualification."""
    c = view.physical
    require(
        extra and (not c.slots or extra[0].shift > c.slots[-1].shift),
        "Continuation must begin a later shift",
    )
    actual = replace(c, slots=(*c.slots, *extra))
    admit(actual)
    if view.changed:
        forecast = replace(view.expected, slots=actual.slots, rows=actual.rows)
        forecast = site_windows(forecast, view.holds)
        require(
            forecast.slots[: len(c.slots)] == view.expected.slots,
            "Continuation changed a planning window",
        )
    else:
        forecast = actual
    return replace(view, physical=actual, expected=forecast)


def earliest_limit(view):
    """Skip attempts that cannot even reach a known release or protected slot."""
    case = view.expected
    return max(
        case.cutoff,
        max((j.earliest for j in eligible(case).values()), default=case.cutoff),
        max(
            (h.estimated for h in view.holds if h.estimated is not None),
            default=case.cutoff,
        ),
        max((b.start for b in case.locks), default=case.cutoff),
    )


def tiny_domains(c, policy):
    """Preserve all possible full placements while narrowing the exact search.

    On long calendars even seven jobs have a huge Cartesian product. Traverse
    the DAG both ways, snapping optimistic bounds to supplied start slots. An
    empty necessary domain requests a later calendar before enumeration.
    The tightened windows are private to the search, never source facts.
    """
    if len(c.jobs) > policy.exact_jobs or c.inspections or not c.slots:
        return c, False
    jobs = eligible(c)
    if forced(c, jobs):
        return c, False
    weights = {}
    for k, j in jobs.items():
        for edge in j.parents:
            p = edge.parent
            if p not in jobs:
                continue
            gap = jobs[p].minutes if edge.kind in {"FS", "AFTER", "FF"} else 0
            gap += edge.lag - (j.minutes if edge.kind in {"FF", "SF"} else 0)
            weights[p, k] = max(weights.get((p, k), gap), gap)
    try:
        order = list(
            TopologicalSorter(
                {k: {p for p, x in weights if x == k} for k in jobs}
            ).static_order()
        )
    except CycleError:
        return c, False
    starts = [s.start for s in c.slots]
    first, last = {}, {}
    pins = {b.key: b.start for b in c.locks}
    for k in order:
        lower = max(
            [
                jobs[k].earliest,
                pins.get(k, c.cutoff),
                *(first[p] + w for (p, x), w in weights.items() if x == k),
            ]
        )
        i = bisect_left(starts, lower)
        if i == len(starts):
            return c, True
        first[k] = starts[i]
    reduced = c.jobs.copy()
    for k in reversed(order):
        j = jobs[k]
        upper = min(
            [
                pins.get(k, starts[-1]),
                j.latest - j.minutes if j.latest is not None else starts[-1],
                *(last[x] - w for (p, x), w in weights.items() if p == k),
            ]
        )
        i = bisect_right(starts, upper) - 1
        if i < 0 or starts[i] < first[k]:
            # A hard latest finish or protected start may be impossible.
            # Avoid excluding otherwise schedulable work from a partial plan.
            return c, False
        last[k] = starts[i]
        reduced[k] = replace(j, earliest=first[k], latest=last[k] + j.minutes)
    return replace(c, jobs=reduced), False


def complete_small(c, prior, policy, deadline):
    """Recover a feasible full census missed by a greedy list on a tight calendar.

    The recovery is a coverage change. It never reports savings against an
    unpriced or omitted aircraft, even if the earlier subtotal was larger.
    """
    if (
        not prior.plan.blocked
        or prior.status not in ("VERIFIED", "OPTIMAL")
        or len(c.jobs) > policy.exact_jobs
        or prior.plan.blocked == forced(c, eligible(c))
    ):
        return prior
    proof = exact(c, node_limit=policy.exact_nodes, deadline=deadline)
    p = proof.plan
    new = p is not None and p.blocked.keys() < prior.plan.blocked.keys()
    entry = Trial(
        "required coverage",
        proof.seconds,
        "restored coverage" if new else "no complete placement",
        p.total if p else None,
        known_subtotal(p) if p else None,
        tuple(sorted(priced(p))) if p else (),
        len(p.blocked) if p else None,
        None,
        dict(oracle=proof.status, nodes=proof.nodes),
    )
    return replace(
        prior,
        trials=(*prior.trials, entry),
        plan=p if new else prior.plan,
        selected="required coverage" if new else prior.selected,
        seconds=prior.seconds + proof.seconds,
        status=proof.status if proof.status in ("LIMIT", "OPTIMAL") else prior.status,
        lower_bound=proof.lower_bound if new else prior.lower_bound,
    )


def solve(
    view: Projection,
    method,
    *,
    calendars=(),
    evidence=None,
    crew=CREW,
    policy=POLICY,
    deadline=None,
):
    """Evaluate the projected schedule and verify the in-hand subset separately.

    calendars yields successive batches of authorized future slots. A finite
    stream stops at exhaustion. Give any unbounded source a search deadline.
    Always expose incomplete status if a release, qualification or slot is
    missing. The caller must never advertise a partial result as complete.
    """
    future = iter(calendars)
    history = []
    first_incumbent = None
    best = None
    horizon = earliest_limit(view)

    def out_of_time():
        return deadline is not None and perf_counter() >= deadline

    def extend():
        nonlocal view
        if out_of_time():
            return False
        extra = next(future, None)
        if extra is None:
            return False
        view = append(view, tuple(extra))
        return True

    while (
        not view.expected.slots or view.expected.slots[-1].start < horizon
    ) and extend():
        pass
    while True:
        c, needs_later = tiny_domains(view.expected, policy)
        if needs_later and extend():
            continue
        try:
            began = perf_counter()
            proposal = optimize(c, method, policy=policy, deadline=deadline)
            if first_incumbent is None:
                first_incumbent = began + proposal.first_incumbent_s
        except TimeoutError:
            if best is None:
                raise
            reason = "SEARCH_LIMIT"
            break
        proposal = complete_small(c, proposal, policy, deadline)
        plan = proposal.plan
        permanent = forced(c, eligible(c)) if plan.blocked else {}
        retry = plan.blocked.keys() - permanent.keys()
        history.append(
            Attempt(
                len(c.slots),
                c.slots[-1].end if c.slots else None,
                proposal.status,
                len(plan.blocked),
                len(retry),
            )
        )
        # Never trade away completed coverage on a longer calendar. Only
        # identical masks can earn a cost improvement.
        if (
            best is None
            or plan.blocked.keys() < best[1].plan.blocked.keys()
            or (
                plan.blocked.keys() == best[1].plan.blocked.keys()
                and better(best[1].plan, plan)
            )
        ):
            best = (view, proposal)
        if proposal.status not in ("VERIFIED", "OPTIMAL") or any(
            t.decision == "verification failed" for t in proposal.trials
        ):
            reason = "SEARCH_LIMIT" if proposal.status == "LIMIT" else "REJECTED_TRIAL"
            break
        if not plan.blocked:
            reason = "COMPLETE"
            break
        if not retry:
            reason = "UNRESOLVED_HARD_INPUTS"
            break
        if not extend():
            reason = (
                "SEARCH_LIMIT"
                if out_of_time()
                else "NO_PLACEMENT_WITH_AVAILABLE_CALENDARS"
            )
            break
    solved_at = perf_counter()
    selected, solution = best
    chosen = solution.plan
    witnesses = 0
    if evidence is not None:
        chosen = prefer(selected.expected, chosen, evidence, crew)
    crew_at = perf_counter()
    if evidence is not None:
        witnesses = verify_development(selected.expected, chosen)
    checked = check(selected, chosen)
    require(
        checked.complete or reason != "COMPLETE",
        "Incomplete plan classified as complete",
    )
    return Outcome(
        solution,
        checked,
        tuple(history),
        reason,
        witnesses,
        first_incumbent,
        solved_at,
        crew_at,
    )


def schedule(
    case, method, *, material=(), index=None, holds=(), arrival_policy=None, **kwargs
):
    """Public planning entry point for normalized data and an as-known ETRAC feed."""
    policy = {} if arrival_policy is None else {"policy": arrival_policy}
    return solve(project(case, material, index, holds, **policy), method, **kwargs)
