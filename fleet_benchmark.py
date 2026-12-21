"""Matched synthetic method and refresh matrices with real browser delivery."""

import argparse
from dataclasses import asdict
from importlib.metadata import version
import json
from pathlib import Path
import platform
import subprocess
from time import perf_counter

from benchmark import changes
from fleet_cost import compare
from fleet_cycle import CREW, CYCLE_BUDGET, POLICY, run_cycle
from fleet_intake import require
from fleet_search import METHODS
from fleet_source import CAL, SCENES, SIZES, SUITES, ZONE, capture
from refresh import Store
from workload import digest, encode

REFRESH = ("full", "delta", "reuse")
COMPONENTS = (
    "model",
    "fgi_scope",
    "refresh",
    "planner",
    "verify",
    "inspections",
    "inspection_events",
    "experience",
    "benchmark",
    "workload",
    "shift_cycle",
    "shift_calendar",
    "etrac",
    "check_readiness",
    "fleet_source",
    "fleet_intake",
    "fleet_search",
    "fleet_global",
    "fleet_neighborhood",
    "fleet_deadlines",
    "fleet_certificate",
    "fleet_baseline",
    "fleet_oracle",
    "fleet_dispatch",
    "fleet_beam",
    "fleet_cost",
    "fleet_exchange",
    "fleet_ranks",
    "fleet_slack",
    "fleet_crew",
    "fleet_bound",
    "fleet_board",
    "fleet_cycle",
    "fleet_benchmark",
)


def implementation():
    home = Path(__file__).parent
    files = [x + ".py" for x in COMPONENTS] + [
        "web/fleet-board.css",
        "web/fleet-board.js",
    ]
    return digest(encode({k: digest((home / k).read_bytes()) for k in files}))


def revision():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).parent,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return "unversioned"


def resource_limits(root=Path("/sys/fs/cgroup")):
    """Record only quantitative ceilings when exposed by Linux cgroup v2."""
    limits = {"cpu_quota": "unreported", "memory_gib": "unreported"}
    try:
        quota, period = (root / "cpu.max").read_text().split()
        if quota.isdecimal() and period.isdecimal() and int(period):
            limits["cpu_quota"] = f"{int(quota) / int(period):.4g}"
    except (OSError, ValueError):
        pass
    try:
        memory = (root / "memory.max").read_text().strip()
        if memory.isdecimal():
            limits["memory_gib"] = f"{int(memory) / 2**30:.4g}"
    except (OSError, ValueError):
        pass
    return limits


def metadata(suite, size, matrix, offset, source, refresh_method, *, chromium):
    return dict(
        version=3,
        refresh_method=refresh_method if matrix == "refresh" else None,
        scenario="synthetic-economic-fleet",
        suite=suite,
        size=size,
        matrix=matrix,
        offset=offset,
        git=revision(),
        implementation=implementation(),
        source=source,
        runtime=dict(
            python=platform.python_version(),
            os=platform.system(),
            arch=platform.machine(),
            numpy=version("numpy"),
            scipy=version("scipy"),
            playwright=version("playwright"),
            chromium=chromium,
            **resource_limits(),
        ),
        budget=asdict(CYCLE_BUDGET),
        policy=asdict(POLICY),
        preference=asdict(CREW) | {"roles": sorted(CREW.roles)},
        display="complete-chromium-1440-390",
        zone=ZONE,
    )


def paired(control, p, old, work):
    comparison = asdict(compare(control, p))
    return dict(economics=comparison, dispatch=changes(old, work))


def run(
    home,
    *,
    size=50000,
    suite="development",
    matrix="methods",
    offset=0,
    refresh_method="closeout",
):
    from check_readiness import browser_probe

    labels = METHODS if matrix == "methods" else REFRESH
    if (
        matrix not in ("methods", "refresh")
        or offset not in range(len(labels))
        or refresh_method not in METHODS
    ):
        raise ValueError("Invalid comparison")
    home.mkdir(parents=True, exist_ok=False)
    source = home / "source"
    sha = capture(source, size, suite)
    stores = {key: Store(CAL, zone=ZONE) for key in labels}
    past = {key: None for key in labels}
    rows = []
    with browser_probe() as probe:
        header = metadata(
            suite,
            size,
            matrix,
            offset,
            sha,
            refresh_method,
            chromium=probe.chromium_version,
        )
        (home / "settings.json").write_bytes(encode(header))
        for i, scene in enumerate(SCENES):
            results = {}
            for j in range(len(labels)):
                label = labels[(i + j + offset) % len(labels)]
                method, mode = (
                    (label, "reuse") if matrix == "methods" else (refresh_method, label)
                )
                if scene == "recovery":
                    stores[label] = Store(CAL, zone=ZONE)
                if scene == "fallback" and mode != "full":
                    stores[label].seals["A26"] = "deliberate invalidation"
                try:
                    # The synthetic site cutoff is signalled immediately before the first pull.
                    cutoff = perf_counter()
                    r, past[label], plan, work = run_cycle(
                        source,
                        home / scene / label,
                        stores[label],
                        scene,
                        method,
                        mode,
                        sha,
                        past[label],
                        probe,
                        cutoff_clock=cutoff,
                    )
                    r["label_key"] = label
                    (home / scene / label / "cycle.json").write_bytes(encode(r))
                    results[label] = (r, plan, work)
                    print(
                        scene,
                        label,
                        "board",
                        r["board_s"],
                        "forecast",
                        r["forecast_s"],
                        "fleet",
                        r["penalty"],
                        "priced",
                        len(r["known_priced"]),
                        "subtotal",
                        r["subtotal"],
                        "blocked",
                        sum(r["blocked"].values()),
                        "selected",
                        r["selected"],
                        "development",
                        r["crew"]["development"],
                        flush=True,
                    )
                except Exception as exc:
                    (home / "failure.json").write_bytes(
                        encode(
                            dict(
                                scene=scene,
                                label=label,
                                elapsed=perf_counter() - cutoff,
                                error=type(exc).__name__,
                                message=str(exc),
                            )
                        )
                    )
                    raise
            ref, control, old = results[labels[0]]
            for label, (row, plan, work) in results.items():
                require(
                    ref["inputs"]["normalized"] == row["inputs"]["normalized"],
                    "different normalized inputs",
                )
                row["paired"] = paired(control, plan, old, work)
                rows.append(row)
            (home / "completed.json").write_bytes(encode(header | {"rows": rows}))
    require(
        implementation() == header["implementation"],
        "benchmark code changed during run",
    )
    payload = header | {"rows": rows}
    (home / "report.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
    return payload


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--suite", choices=SUITES, default="development")
    cli.add_argument("--matrix", choices=("methods", "refresh"), default="methods")
    cli.add_argument("--jobs", type=int, choices=SIZES, default=50000)
    cli.add_argument("--offset", type=int, choices=range(len(METHODS)), default=0)
    cli.add_argument("--refresh-method", choices=METHODS, default="closeout")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    doc = run(
        args.out,
        size=args.jobs,
        suite=args.suite,
        matrix=args.matrix,
        offset=args.offset,
        refresh_method=args.refresh_method,
    )
    print(
        "Recorded", len(doc["rows"]), "paths. Run the independent audit for acceptance."
    )
