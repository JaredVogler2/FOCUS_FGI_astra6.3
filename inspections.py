"""Compile the inspection ledger into ordinary, resource-constrained FGI work.

A baseline SOI is the final release of that operation. Opening and revalidation
are appointments on it. Estimated CI findings exist only in the forecast.
"""

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from urllib.parse import quote

from inspection_events import Balance, replay, visible
from model import Edge, Job, admit


@dataclass(frozen=True)
class Activity:
    baseline: str
    phase: str


@dataclass(frozen=True)
class InspectionGraph:
    revision: str
    balances: dict[str, Balance]
    activities: dict[str, Activity]
    estimates: frozenset[str]
    deferred: frozenset[str]
    originals: dict[str, Job]


def revision(specs, facts, cutoff):
    payload = [
        cutoff,
        [asdict(s) for s in sorted(specs, key=lambda s: s.key)],
        [asdict(e) for e in visible(specs, facts, cutoff)],
    ]
    return sha256(
        json.dumps(payload, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def appointment(template, parent, dependencies):
    """Both inspection appointments respect the original entry conditions."""
    limits = [v for v in (parent.latest, template.latest) if v is not None]
    return replace(
        template,
        parents=tuple(
            dict.fromkeys((*parent.parents, *template.parents, *dependencies))
        ),
        parts=tuple(dict.fromkeys((*parent.parts, *template.parts))),
        earliest=max(parent.earliest, template.earliest),
        latest=min(limits) if limits else None,
        hold=parent.hold or template.hold,
    )


def prepare(case, specs, facts):
    """Materialize a fresh case at its physical cutoff. Never mutate a prior snapshot.

    Source jobs already in the census must agree with the issued tag record.
    A completed SOI can only leave the work list via authoritative evidence.
    """
    if case.inspections is not None:
        raise ValueError("Prepare each inspection plan from its unexpanded source")
    admit(case)
    specs, facts = tuple(specs), tuple(facts)
    states = replay(specs, facts, case.cutoff)
    if not states:
        return case
    jobs, completed = case.jobs.copy(), case.completed.copy()
    opened = {r.aircraft: set(r.open_jobs) for r in case.rows}
    activities, originals = {}, {}
    estimates, deferred = set(), set()
    reserved = (
        set(jobs)
        | set(completed)
        | {tag.key for state in states.values() for tag in state.tags}
    )

    def add_phase(base, phase, job, conditional=False, index=0):
        key = f"~ci/{quote(base, safe='')}/{phase}/{index:04}"
        if key in reserved or key in jobs:
            raise ValueError("Collision with inspection planning activity")
        jobs[key] = job
        opened[job.aircraft].add(key)
        activities[key] = Activity(base, phase)
        if conditional:
            deferred.add(key)
        if phase == "estimate":
            estimates.add(key)
        return Edge(key)

    def finish(key, when, aircraft):
        if key in completed and completed[key][1] != when:
            raise ValueError("Conflicting inspection completion")
        # Only an end point is known. Never infer a historical duration.
        completed.setdefault(key, (when, when))
        opened[aircraft].discard(key)

    for key, state in states.items():
        spec = state.spec
        a = spec.link.aircraft
        parent = jobs.get(key)
        if (
            a not in opened
            or not parent
            or parent.aircraft != a
            or parent.rework
            or (key not in opened[a] and key not in completed)
        ):
            raise ValueError("Unresolved baseline in inspection mapping")
        originals[key] = parent
        if key in completed and state.closed is None:
            raise ValueError("Baseline closed without inspection acceptance evidence")
        for tag in state.tags:
            if tag.key in jobs and jobs[tag.key] != tag.work:
                raise ValueError("Conflicting actual CI job")
            jobs[tag.key] = tag.work
            if tag.state == "resolved":
                finish(tag.key, tag.ended, a)
            elif tag.key in completed:
                raise ValueError("Conflicting actual CI status")
            elif tag.state == "cancelled":
                opened[a].discard(tag.key)
            else:
                opened[a].add(tag.key)
        if state.closed is not None:
            finish(key, state.closed, a)
            continue
        if state.validated is not None:
            continue
        deferred.add(key)
        started = ()
        if state.started is None:
            begin = add_phase(key, "opening", appointment(spec.opening, parent, ()))
            started = (begin,)
        # First N issued findings consume slots 1...N, including closed findings.
        # The remaining conditional keys are stable across unchanged cutoffs.
        findings = [Edge(t.key) for t in state.outstanding]
        for index in range(len(state.tags) + 1, len(state.tags) + 1 + state.remaining):
            estimate = replace(spec.estimate, parents=spec.estimate.parents + started)
            findings.append(add_phase(key, "estimate", estimate, True, index))
        review = add_phase(
            key,
            "revalidation",
            appointment(spec.validation, parent, (*started, *findings)),
            not state.can_validate,
        )
        jobs[key] = replace(parent, parents=(*parent.parents, review))

    # Only finish gates can use an endpoint-only anchor, or refer to final close.
    # Fail visibly on unsupported baseline start / overlap interpretations.
    for k, j in jobs.items():
        for e in j.parents:
            if (
                e.parent in activities
                and k not in activities
                and k != activities[e.parent].baseline
            ):
                raise ValueError("External dependency on a private inspection activity")
            if (
                e.parent in states
                or (e.parent in completed and e.parent not in case.completed)
            ) and (e.kind not in ("FS", "AFTER") or e.lag < 0):
                raise ValueError(
                    "Inspection release requires nonnegative finish precedence"
                )
    for key, state in states.items():
        if any(e.parent == key for t in state.tags for e in t.work.parents):
            raise ValueError(
                "CI tag linked to baseline finish instead of inspection start"
            )
    for lock in case.locks:
        if lock.key in activities or lock.key in deferred:
            raise ValueError(
                "Unconfirmed inspection conflicts with protected commitment"
            )
    rows = tuple(
        replace(
            r,
            open_jobs=tuple(sorted(opened[r.aircraft])),
            status=r.status if opened[r.aircraft] else "no_open_work",
        )
        for r in case.rows
    )
    graph = InspectionGraph(
        revision(specs, facts, case.cutoff),
        states,
        activities,
        frozenset(estimates),
        frozenset(deferred),
        originals,
    )
    result = replace(case, jobs=jobs, rows=rows, completed=completed, inspections=graph)
    admit(result)
    return result
