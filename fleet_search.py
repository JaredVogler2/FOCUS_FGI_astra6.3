"""Bounded fleet search with a verified incumbent and comparable-coverage gate."""

from dataclasses import asdict, dataclass
from math import isfinite
from time import perf_counter

from benchmark import changes, lead
from fleet_baseline import baseline
from fleet_beam import beam
from fleet_cost import Comparison, compare, known_subtotal, priced
from fleet_dispatch import MissedLock, Network, SearchLimit, remaining
from fleet_exchange import exchange
from fleet_global import compress, guide
from fleet_neighborhood import improve
from fleet_oracle import exact
from model import Plan
from planner import price
from verify import verify
from workload import digest, encode

METHODS = ("baseline", "delay", "search", "capacity", "closeout", "restart")
RESTART_ORDER = "capacity-0-roster"


@dataclass(frozen=True)
class SearchPolicy:
    # Fixed synthetic development budget. A hard wall clock can end a run sooner.
    rank_window: int = 9
    perturbations: int = 0
    exact_jobs: int = 7
    exact_nodes: int = 50000
    exchange: bool = True
    flow: bool = False
    guides: tuple[str, ...] = ("scarce",)
    control_order: bool = False
    beams: tuple[str, ...] = ()
    beam_width: int = 96
    capacity_nodes: int = 30000
    capacity_offsets: tuple[int, ...] = (0, 2)
    close_cells: int = 512
    close_width: int = 30
    close_passes: int = 3
    close_group: int = 2
    close_after: int = 1
    close_radius: int = 1
    close_nodes: int = 5000
    close_seconds: float = 20

    def __post_init__(self):
        if (
            not 2 <= self.rank_window <= 14
            or self.perturbations not in range(9)
            or self.exact_jobs not in range(11)
            or self.exact_nodes < 1
            or not 1 <= self.beam_width <= 2048
            or type(self.capacity_nodes) is not int
            or not 1 <= self.capacity_nodes <= 100000
            or any(
                type(k) is not int or not (1 <= k <= cap)
                for k, cap in (
                    (self.close_width, 64),
                    (self.close_passes, 6),
                    (self.close_group, 30),
                    (self.close_radius, 63),
                    (self.close_nodes, 100000),
                )
            )
            or type(self.close_cells) is not int
            or not 0 <= self.close_cells <= 4096
            or type(self.close_after) is not int
            or not 0 <= self.close_after < self.close_width
            or type(self.close_seconds) not in (float, int)
            or not isfinite(self.close_seconds)
            or not 0 < self.close_seconds <= 60
            or not self.capacity_offsets
            or self.capacity_offsets[0] != 0
            or any(type(i) is not int or not 0 <= i < 10 for i in self.capacity_offsets)
            or len(set(self.capacity_offsets)) != len(self.capacity_offsets)
            or not set(self.beams) <= {"load", "duration"}
            or not set(self.guides) <= {"scarce", "reverse", "overlap"}
        ):
            raise ValueError("Invalid bounded search settings")


@dataclass(frozen=True)
class Trial:
    name: str
    seconds: float
    decision: str
    total: int | None
    subtotal: int | None
    covered: tuple[str, ...]
    blocked: int | None
    delta: Comparison | None
    details: dict


@dataclass(frozen=True)
class Solution:
    plan: Plan
    selected: str
    trials: tuple[Trial, ...]
    first_incumbent_s: float
    seconds: float
    status: str
    lower_bound: int | None

    @property
    def label(self):
        return (
            "proved optimum" if self.status == "OPTIMAL" else "best verified plan found"
        )


def completion_order(n, p):
    return tuple(
        sorted(
            n.rows,
            key=lambda a: (a in n.uncertain, p.finish[a] is None, p.finish[a] or 0, a),
        )
    )


def exchange_order(n, plan, round_number):
    """Rank simultaneous nearby interchanges using the incumbent's actual finishes.

    The estimate holds others fixed and exchanges release times. Physical
    decoding and fleet-wide repricing are mandatory even for a promising move.
    """
    order = list(completion_order(n, plan))
    candidates = []
    for i, a in enumerate(order):
        if plan.penalties[a] is None:
            continue
        for j in range(i + 1, min(len(order), i + 5)):
            b = order[j]
            if plan.penalties[b] is None:
                continue
            ra, rb = n.c.rules[a], n.c.rules[b]
            ea, eb = plan.finish[a] - ra.lag, plan.finish[b] - rb.lag
            amount = (
                price(ra, eb + ra.lag - n.due[a])
                + price(rb, ea + rb.lag - n.due[b])
                - plan.penalties[a]
                - plan.penalties[b]
            )
            candidates.append((amount, j - i, i, j))
    # Also explore a near tie when all completion estimates look locally ordered.
    changed = set()
    for amount, _, i, j in sorted(candidates)[round_number:]:
        if i not in changed and j not in changed:
            if amount >= 0 and changed:
                break
            order[i], order[j] = order[j], order[i]
            changed.update((i, j))
    return tuple(order)


def displacement(c, old, new):
    prior = {b.key: b for b in old.work}
    edited = {b.key: b for b in new.work if b != prior.get(b.key)}
    moved = sum(k in prior and prior[k].start != b.start for k, b in edited.items())
    return edited, dict(
        moved=moved,
        same_time_reassigned=len(edited) - moved,
        dispatch=changes(lead(c, old), lead(c, new)),
    )


def edits_for(e):
    return [[k, b.start, *b.crew] for k, b in sorted(e.items())]


def refine(c, base, policy, deadline, *, witness_last=False):
    """Reprice each pass against the preceding verified physical schedule.

    Return one proposal for the entire batch. Intermediate plans are evidence
    only. Store the booking differences needed to reconstruct them from the
    starting plan. A fault or a time limit discards all intermediate gains.
    The second start also needs a witness for its final proposal, even if
    it loses the fleet comparison and never becomes an accepted plan.
    """
    turns = len(c.slots)
    compact = 0 < turns <= 64 and 0 < turns * len(base.work) <= policy.close_cells
    count = 1 if compact else policy.close_passes
    details = dict(compact=compact, slices=[])
    stages, touched = [], set()
    repeated = 0
    previous = base
    for i in range(count):
        remaining(deadline)
        offset = i % policy.close_group
        result = improve(
            c,
            previous,
            width=turns if compact else policy.close_width,
            group=turns if compact else policy.close_group,
            after=turns - 1 if compact else policy.close_after,
            radius=turns if compact else policy.close_radius,
            offset=offset,
            nodes=policy.close_nodes,
            seconds=policy.close_seconds,
            deadline=deadline,
        )
        details["status"] = result.status
        details["slices"].extend(asdict(s) for s in result.slices)
        if result.status != "COMPLETE":
            return base, details
        proposal = result.plan
        if count > 1 or witness_last:
            edits, movement = displacement(c, previous, proposal)
            if witness_last and i + 1 == count:
                details["last_edits"] = edits_for(edits)
        if count > 1:
            repeated += len(touched.intersection(edits))
            touched.update(edits)
            stage = dict(
                offset=offset,
                count=len(result.slices),
                subtotal=known_subtotal(proposal),
                total=proposal.total,
                **movement,
            )
            if i + 1 < count:
                if proposal is not previous:
                    verify(c, proposal)
                    change = compare(previous, proposal)
                    if not (
                        change.comparable
                        and not change.newly_blocked
                        and change.covered_change < 0
                        and change.covered_change
                        == -sum(s.improvement for s in result.slices)
                    ):
                        raise ValueError("Unverified intermediate improvement")
                stage["edits"] = edits_for(edits)
            stages.append(stage)
        previous = proposal
    net, summary = displacement(c, base, previous)
    if count > 1:
        details.update(
            passes=stages, revisits=repeated, restored=len(touched) - len(net)
        )
    details.update(summary)
    return previous, details


def optimize(
    case, method="search", *, policy=SearchPolicy(), deadline=None, on_verified=None
):
    """Return a verified plan. Deadline is a monotonic search cutoff before publication.

    The frozen method is run on all paths. A candidate earns the incumbent only
    after independent feasibility and cost checks, with identical priced and
    finished aircraft and no newly missing operation. Report every rejected trial.
    """
    if method not in METHODS:
        raise ValueError("Unknown scheduling method")
    start = perf_counter()
    best = None
    first = None
    trials = []
    status = "VERIFIED"
    selected = "baseline"
    bound = None
    alternate = None

    def snapshot(name, t0, decision, plan=None, delta=None, **details):
        trials.append(
            Trial(
                name,
                round(perf_counter() - t0, 6),
                decision,
                plan.total if plan else None,
                known_subtotal(plan) if plan else None,
                tuple(sorted(priced(plan))) if plan else (),
                len(plan.blocked) if plan else None,
                delta,
                details,
            )
        )

    def keep(name, plan):
        nonlocal best, first, selected
        best = plan
        selected = name
        if first is None:
            first = perf_counter() - start
        if on_verified:
            on_verified(name, plan)

    def observed(order, plan):
        # The pinned solver invokes its observer only after the independent audit.
        if best is None:
            keep("baseline-first", plan)
        remaining(deadline)

    def result():
        if best is None:
            raise TimeoutError("No verified schedule before search cutoff")
        return Solution(
            best,
            selected,
            tuple(trials),
            first,
            perf_counter() - start,
            status,
            bound if bound is not None else (0 if best.total is not None else None),
        )

    def consider(name, t0, proposal, **details):
        remaining(deadline)
        if proposal is not best:
            try:
                verify(case, proposal)
            except ValueError as exc:
                # Report the rejection and leave the verified incumbent intact.
                # A verification error disqualifies a method in the benchmark.
                snapshot(name, t0, "verification failed", error=str(exc), **details)
                return False
        remaining(deadline)
        change = compare(best, proposal)
        if not change.comparable:
            decision = (
                "coverage differs"
                if (
                    change.lost_finish
                    or change.gained_finish
                    or change.lost_price
                    or change.gained_price
                )
                else "no priced aircraft"
            )
        elif change.newly_blocked:
            decision = "new unplaced work"
        elif change.covered_change >= 0:
            decision = "tie" if change.covered_change == 0 else "more expensive"
        else:
            decision = "accepted"
            keep(name, proposal)
        snapshot(name, t0, decision, proposal, change, **details)
        return decision == "accepted"

    name = "baseline"
    t0 = start
    try:
        remaining(deadline)
        control = baseline(case, observe=observed)
        keep(name, control)
        snapshot(name, t0, "incumbent", control)
        remaining(deadline)
        if method == "baseline" or not control.finish:
            return result()

        name = "delay"
        t0 = perf_counter()
        network = Network(case)
        order = network.dispatch_order()
        tried = set()

        def generate(label, sequence, mode="critical", conserve=False, begin=None):
            nonlocal name, t0, alternate
            name = label
            t0 = begin if begin is not None else perf_counter()
            remaining(deadline)
            key = (sequence, mode, conserve)
            if key in tried:
                snapshot(name, t0, "duplicate", order=sequence)
                return
            tried.add(key)
            try:
                p = network.generate(
                    sequence, mode=mode, conserve=conserve, deadline=deadline
                )
            except MissedLock:
                snapshot(name, t0, "missed commitment", order=sequence)
                return
            consider(name, t0, p, order=sequence, mode=mode, conserve=conserve)
            if (
                method == "restart"
                and name == RESTART_ORDER
                and trials[-1].decision in ("accepted", "tie", "more expensive")
            ):
                alternate = p

        generate("delay", order, begin=t0)
        if method == "delay":
            return result()
        if policy.control_order:
            generate("control-critical", completion_order(network, control))
        name = "rank-dp"
        t0 = perf_counter()
        refined = network.refine_order(
            order, width=policy.rank_window, deadline=deadline
        )
        generate(name, refined, conserve=True, begin=t0)
        if policy.flow:
            generate("flow", refined, mode="flow", conserve=True)
        for mode in policy.guides:
            generate(mode, refined, mode=mode, conserve=True)
            generate(mode + "-roster", refined, mode=mode, conserve=False)
        if len(refined) <= 50 and all(
            best.finish[a] is not None for a in set(refined) - network.uncertain
        ):
            for method_name in policy.beams:
                name = "beam-" + method_name
                t0 = perf_counter()
                sequence = beam(
                    network,
                    refined,
                    width=policy.beam_width,
                    method=method_name,
                    deadline=deadline,
                )
                generate(name, sequence, mode="scarce", begin=t0)
                generate(name + "-reserve", sequence, mode="scarce", conserve=True)
        for i in range(policy.perturbations):
            generate(
                f"bottleneck-{i + 1}",
                exchange_order(network, best, i),
                mode="flow" if i % 2 else "critical",
                conserve=True,
            )

        if policy.exchange:
            name = "assignment"
            t0 = perf_counter()
            r = exchange(network, best, deadline=deadline)
            consider(
                name,
                t0,
                r.plan,
                groups=r.groups,
                changed=r.changed,
                conditional_cost=r.conditional_cost,
            )
        if method in ("capacity", "closeout", "restart"):
            # Preserve the full bounded-search incumbent, including the
            # reservation exchange. No relaxed solution can be published.
            name = "capacity-model"
            t0 = perf_counter()
            remaining(deadline)
            covered = priced(best)
            trade, model = compress(network, covered)
            if (
                model is None
                or len(model.names) > 50
                or len(model.names) * sum(model.demand) > 3_000_000
            ):
                snapshot(name, t0, "outside ordering model", trade=trade)
            else:
                prefix = tuple(a for a in refined if a in model.names)
                suffix = tuple(a for a in refined if a not in model.names)
                for offset in policy.capacity_offsets:
                    name = f"order-{offset}"
                    if offset:
                        t0 = perf_counter()
                    ordering = guide(
                        model,
                        prefix,
                        offset,
                        budget=policy.capacity_nodes,
                        deadline=deadline,
                    )
                    sequence = ordering.order + suffix
                    if not offset:
                        if ordering.bound > known_subtotal(best):
                            raise ValueError(
                                "Capacity bound exceeds a verified incumbent"
                            )
                        if best.total is not None:
                            bound = ordering.bound
                    snapshot(
                        name,
                        t0,
                        "ranking",
                        trade=trade,
                        offset=offset,
                        model_status=ordering.status,
                        subset_states=ordering.expanded,
                        discovered=ordering.discovered,
                        objective=ordering.value,
                        covered_bound=None if offset else ordering.bound,
                        covered_names=tuple(sorted(covered)),
                        order=sequence,
                    )
                    if ordering.status == "LIMIT":
                        status = "LIMIT"
                    generate(
                        f"capacity-{offset}", sequence, mode="scarce", conserve=True
                    )
                    generate(f"capacity-{offset}-roster", sequence, mode="scarce")
                if bound is not None and best.total < bound:
                    raise ValueError("Physical improvement conflicts with the bound")
        # Every method has the complete path of its predecessor. Never use a
        # surrogate objective, an unverified seed or an intermediate solution
        # as an incumbent. The optional second start must beat the best result
        # from the entire first path, including all of its closeout passes.
        primary = best
        for stage_name in METHODS[4 : METHODS.index(method) + 1]:
            name = stage_name
            t0 = perf_counter()
            remaining(deadline)
            restarting = name == "restart"
            starting = primary
            origin = {}
            if restarting:
                if alternate is None or alternate is primary:
                    snapshot(
                        name,
                        t0,
                        "duplicate",
                        starting=RESTART_ORDER,
                        reason="already selected"
                        if alternate is primary
                        else "unavailable",
                    )
                    continue
                change = compare(primary, alternate)
                if (
                    not change.comparable
                    or primary.blocked.keys() != alternate.blocked.keys()
                ):
                    snapshot(name, t0, "coverage differs", starting=RESTART_ORDER)
                    continue
                starting = alternate
                origin = dict(
                    starting=RESTART_ORDER,
                    source_id=digest(
                        encode(sorted((b.key, b.start, b.crew) for b in starting.work))
                    ),
                )
            try:
                candidate, details = refine(
                    case, starting, policy, deadline, witness_last=restarting
                )
            except ImportError as exc:
                status = "LIMIT"
                snapshot(name, t0, "solver unavailable", dependency=exc.name, **origin)
                return result()
            except (ValueError, RuntimeError, ArithmeticError) as exc:
                status = "FAILED"
                snapshot(
                    name,
                    t0,
                    "solver failure",
                    kind=type(exc).__name__,
                    error=str(exc),
                    **origin,
                )
                return result()
            details.update(origin)
            if details["status"] != "COMPLETE":
                status = details["status"]
                snapshot(
                    name,
                    t0,
                    "search cutoff"
                    if status == "LIMIT"
                    else "unsupported neighborhood",
                    **details,
                )
                return result()
            remaining(deadline)
            if (
                bound is not None
                and candidate.total is not None
                and candidate.total < bound
            ):
                raise ValueError("Physical closeout conflicts with the bound")
            consider(name, t0, candidate, **details)
            if trials[-1].decision == "verification failed":
                status = "FAILED"
                return result()
        if len(network.jobs) <= policy.exact_jobs:
            name = "enumeration"
            t0 = perf_counter()
            # A partial heuristic schedule is not an admissible exact incumbent.
            unrestricted = best.blocked == network.blocked
            proof = exact(
                case,
                incumbent=best if unrestricted else None,
                node_limit=policy.exact_nodes,
                deadline=deadline,
            )
            info = dict(nodes=proof.nodes, feasible=proof.feasible, oracle=proof.status)
            if proof.plan is not None:
                consider(name, t0, proof.plan, **info)
                if proof.status == "OPTIMAL" and best.total == proof.lower_bound:
                    status, bound = "OPTIMAL", proof.lower_bound
            else:
                snapshot(name, t0, "no complete assignment", **info)
            if proof.status == "LIMIT":
                status = "LIMIT"
        remaining(deadline)
    except SearchLimit:
        status = "LIMIT"
        snapshot(name, t0, "search cutoff")
    return result()
