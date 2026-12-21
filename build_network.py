"""Publish or check portable normalized bytes for the seven FGI review cuts."""

import argparse
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from fleet_intake import read, require
from fleet_source import CAL, SCENES, ZONE, capture
from refresh import Store
from replay_graph import ROOT, encode_source, file_for, load_graph, verify_facts, LIMIT


def build(root, jobs=50000, *, write):
    if write:
        root.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "inputs"
        key = capture(source, jobs, "heldout")
        for scene in SCENES:
            sample = read(source, Store(CAL, zone=ZONE), scene, key, "full")
            data = encode_source(sample)
            path = file_for(root, scene)
            if write:
                with path.open("xb") as f:
                    f.write(gzip.compress(data, compresslevel=6, mtime=0))
            began = perf_counter()
            with gzip.open(path, "rb") as f:
                reopened = f.read(LIMIT + 1)
            graph = load_graph(reopened, sample.report["normalized"])
            elapsed = perf_counter() - began
            require(reopened == data, "Network differs from source")
            verify_facts(sample.case, graph)
            print(
                "PASS",
                scene,
                "jobs",
                len(graph.jobs),
                "plain",
                len(data),
                "compressed",
                path.stat().st_size,
                "read_s",
                round(elapsed, 4),
                "source",
                sample.report["normalized"],
                flush=True,
            )
    require(
        {p.name for p in root.iterdir()} == {file_for(root, s).name for s in SCENES},
        "Unexpected graph files",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", type=Path, metavar="NEW_DIRECTORY")
    mode.add_argument("--verify", type=Path, nargs="?", const=ROOT, metavar="DIRECTORY")
    cli.add_argument("--jobs", type=int, choices=[9000, 50000], default=50000)
    args = cli.parse_args()
    build(args.build or args.verify, args.jobs, write=bool(args.build))
