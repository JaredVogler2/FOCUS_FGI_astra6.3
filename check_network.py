"""Time and independently check the published read projections at all cutoffs.

This is a job lookup comparison. It is outside the scheduler readiness gate.
"""

import argparse
from time import perf_counter
from statistics import median

import fleet_release
from fleet_follow import from_source, opening, trace
from fleet_intake import require
from fleet_source import SCENES
from replay_graph import context_for, loaded, verify_facts


def timed(model, scene, method):
    opening.cache_clear()
    loaded.cache_clear()
    fleet_release.checked_dispatch.cache_clear()
    started = perf_counter()
    ctx = method(model, scene, opening(model, scene))
    require(ctx is not None, "No published job network")
    first = trace(ctx, next(iter(ctx.commitments)))
    require(first["node"]["state"] == "Committed", "Expected a real committed SOI")
    return ctx, perf_counter() - started


def compare(model, scene, *, graph_first, all_links):
    results = {}
    for method in (
        (context_for, from_source) if graph_first else (from_source, context_for)
    ):
        results[method] = timed(model, scene, method)
    full, original_s = results[from_source]
    fast, lookup_s = results[context_for]
    verify_facts(full.case, fast.case)
    require(
        all(
            getattr(full, k) == getattr(fast, k)
            for k in (
                "plan",
                "frozen",
                "children",
                "bookings",
                "commitments",
                "blockers",
                "impacts",
                "conditional",
            )
        ),
        "Lookup differs from measured assignments",
    )
    keys = (
        set(full.bookings) | set(full.plan.blocked) | set(full.children)
    ) & full.case.jobs.keys()
    if all_links:
        for k in sorted(keys):
            require(
                trace(full, k) == trace(fast, k), "Different linked evidence for " + k
            )
    print(
        scene,
        "nodes",
        len(keys),
        "original_s",
        round(original_s, 4),
        "indexed_s",
        round(lookup_s, 4),
        "every trace" if all_links else "all fields",
        flush=True,
    )
    return original_s, lookup_s


def inspect(model, *, all_links=True, scenes=SCENES):
    print("Checking", model.suite, model.size, model.selected, flush=True)
    values = [
        compare(model, scene, graph_first=i % 2 == 1, all_links=all_links)
        for i, scene in enumerate(scenes)
    ]
    for label, column in zip(("source", "indexed"), zip(*values), strict=True):
        print(
            label,
            "median",
            round(median(column), 4),
            "max",
            round(max(column), 4),
            flush=True,
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--timeline", choices=("control", "outlook", "both"), default="both"
    )
    args = cli.parse_args()
    if args.timeline != "outlook":
        inspect(fleet_release.replay())
    if args.timeline != "control":
        import forward_release

        inspect(forward_release.replay())
