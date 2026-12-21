"""Matched extension of the frozen study to projected part arrivals.

All six methods use the same ECD-based constraints. Replay both affected
shifts on every workload, all seven on the operational example (heldout),
and all three refresh modes on that same example for the selected method.
"""

import argparse
import json
from pathlib import Path
from time import perf_counter

from fleet_benchmark import REFRESH, implementation as base, metadata, paired
from fleet_intake import require
from fleet_search import METHODS
from fleet_source import CAL, SCENES, SIZES, SUITES, ZONE
from forward_delivery import cycle
from forward_source import capture
from refresh import Store
from workload import digest, encode


def implementation():
    root = Path(__file__).parent
    components = [
        "supply",
        "projection",
        "verify",
        "solver",
        "source",
        "delivery",
        "benchmark",
    ]
    return digest(
        encode(
            dict(
                original=base(),
                **{
                    name: digest((root / f"forward_{name}.py").read_bytes())
                    for name in components
                },
            )
        )
    )


def run(home, *, size=50_000, suite="development", refresh_method=None):
    from check_readiness import browser_probe

    require(
        suite in SUITES
        and size in SIZES
        and (
            refresh_method is None or suite == "heldout" and refresh_method in METHODS
        ),
        "Unregistered forward path",
    )
    home.mkdir(parents=True, exist_ok=False)
    reference = capture(home / "source", size, suite)
    sequence = SCENES if suite == "heldout" else ("busy", "late")
    labels = REFRESH if refresh_method else METHODS
    offset = 0 if refresh_method else list(SUITES).index(suite) % len(labels)
    matrix = "refresh" if refresh_method else "methods"
    past = {m: None for m in labels}
    caches = {m: Store(CAL, zone=ZONE) for m in labels}
    rows = []
    with browser_probe() as probe:
        settings = metadata(
            suite,
            size,
            matrix,
            offset,
            reference,
            refresh_method,
            chromium=probe.chromium_version,
        )
        settings.update(
            scenario="synthetic-arrival-outlook",
            version=1,
            implementation=implementation(),
            scenes=list(sequence),
        )
        (home / "settings.json").write_bytes(encode(settings))
        for scene in sequence:
            i = SCENES.index(scene)
            group = {}
            for j in range(len(labels)):
                label = labels[(i + j + offset) % len(labels)]
                method = refresh_method or label
                mode = (
                    label
                    if refresh_method
                    else ("reuse" if suite == "heldout" else "full")
                )
                if scene == "recovery":
                    caches[label] = Store(CAL, zone=ZONE)
                if scene == "fallback" and mode != "full":
                    caches[label].seals["A26"] = "deliberate invalidation"
                folder = home / scene / label
                cutoff = perf_counter()
                try:
                    r, past[label], plan, work = cycle(
                        home / "source",
                        folder,
                        caches[label],
                        scene,
                        method,
                        mode,
                        reference,
                        past[label],
                        probe,
                        cutoff_clock=cutoff,
                    )
                    r["label_key"] = label
                    (folder / "cycle.json").write_bytes(encode(r))
                    group[label] = (r, plan, work)
                    print(
                        suite,
                        scene,
                        label,
                        "board",
                        r["board_s"],
                        "forecast",
                        r["forecast_s"],
                        "priced",
                        len(r["known_priced"]),
                        "of",
                        len(r["known_finished"]),
                        "fleet",
                        r["penalty"],
                        "subtotal",
                        r["subtotal"],
                        "projected",
                        r["availability"]["conditional_sois"],
                        r["status"],
                        flush=True,
                    )
                except Exception as exc:
                    (home / "failure.json").write_bytes(
                        encode(
                            dict(
                                scene=scene,
                                label=label,
                                seconds=perf_counter() - cutoff,
                                error=type(exc).__name__,
                                message=str(exc),
                            )
                        )
                    )
                    raise
            control, reference_plan, before = group[labels[0]]
            for item, plan, work in group.values():
                require(
                    control["inputs"]["normalized"] == item["inputs"]["normalized"],
                    "Forward arms have different projected inputs",
                )
                item["paired"] = paired(reference_plan, plan, before, work)
                rows.append(item)
            (home / "completed.json").write_bytes(encode(settings | dict(rows=rows)))
    require(
        settings["implementation"] == implementation(), "Changed during measurement"
    )
    result = settings | dict(rows=rows)
    (home / "report.json").write_text(
        json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, choices=SIZES, default=50_000)
    parser.add_argument("--suite", choices=tuple(SUITES), default="development")
    parser.add_argument("--refresh-method", choices=METHODS)
    options = parser.parse_args()
    run(
        options.out,
        size=options.jobs,
        suite=options.suite,
        refresh_method=options.refresh_method,
    )
