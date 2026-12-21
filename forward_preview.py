"""Quick as-of development replay of the ECD cap, correction and arrival."""

import argparse
from pathlib import Path
from time import perf_counter

from check_readiness import browser_probe
from fleet_source import CAL, ZONE, SIZES
from fleet_search import METHODS
from forward_source import capture
from forward_delivery import cycle
from refresh import Store
from workload import encode


def run(root, size, method):
    root.mkdir(exist_ok=False, parents=True)
    source = capture(root / "source", size, "development")
    previous = None
    cache = Store(CAL, zone=ZONE)
    with browser_probe() as probe:
        for scene in ("busy", "late", "removal"):
            row, previous, _, _ = cycle(
                root / "source",
                root / scene,
                cache,
                scene,
                method,
                "reuse",
                source,
                previous,
                probe,
                cutoff_clock=perf_counter(),
            )
            (root / scene / "cycle.json").write_bytes(encode(row))
            print(
                scene,
                row["conclusion"],
                row["placed"],
                row["board_s"],
                row["forecast_s"],
                row["penalty"],
                len(row["known_finished"]),
                len(row["known_priced"]),
                row["availability"],
                flush=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, choices=SIZES, default=9000)
    parser.add_argument("--method", choices=METHODS, default="restart")
    opts = parser.parse_args()
    run(opts.out, opts.jobs, opts.method)
