"""Reopen all 42 heldout forecasts, firm boards and crew lists without a new solve."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_fleet import check
from fleet_release import ARCHIVE, FILES, extract, pack_report
from forward_audit import audit
from forward_decision import ROOT
from forward_source import capture
from workload import encode, digest


def load(home):
    doc = json.loads((home / "heldout.json").read_bytes())
    check(
        doc["matrix"] == "methods" and doc["suite"] == "heldout",
        "Expected matched heldout study",
    )
    audit(doc)
    return doc


def conditional_index(source, doc):
    """A small, hash-bound index keeps phone list filters independent of a solver."""
    from fleet_oracle import forced
    from fleet_source import CAL, SCENES, ZONE
    from forward_projection import propagate
    from forward_source import read
    from model import eligible
    from refresh import Store

    index = {}
    for scene in SCENES:
        group = [r for r in doc["rows"] if r["scene"] == scene]
        names = []
        if (
            group[0]["availability"]["conditional_sois"]
            or group[0]["availability"]["conditional_activities"]
        ):
            sample = read(source, Store(CAL, zone=ZONE), scene, doc["source"], "full")
            c = sample.view.physical
            names = sorted(propagate(c, forced(c, eligible(c))))
        check(
            {r["availability"]["conditional_id"] for r in group}
            == {digest(encode(names))},
            "Conditional job index differs from saved bookings",
        )
        index[scene] = names
    return index


def load_index(home, doc):
    from fleet_source import SCENES

    index = json.loads((home / "conditions.json").read_bytes())
    check(set(index) == set(SCENES), "Missing conditional index")
    for r in doc["rows"]:
        names = index[r["scene"]]
        check(
            names == sorted(set(names))
            and digest(encode(names)) == r["availability"]["conditional_id"],
            "Conditional work index differs from verified availability",
        )
    return {k: frozenset(v) for k, v in index.items()}


def pack(home, run, target):
    doc = load(home)
    pending = conditional_index(run / "source", doc)
    pack_report(doc, run, target)
    with (home / "conditions.json").open("xb") as stream:
        stream.write(encode(pending))


def verify_archive(home=ROOT, *, witnesses=True):
    doc = load(home)
    load_index(home, doc)
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        check(
            capture(directory / "source", doc["size"], "heldout") == doc["source"],
            "Different source",
        )
        (directory / "settings.json").write_bytes(
            encode({k: v for k, v in doc.items() if k != "rows"})
        )
        for row in doc["rows"]:
            out = directory / row["scene"] / row["method"]
            out.mkdir(parents=True)
            for key in FILES:
                (out / key).write_bytes(extract(home / ARCHIVE, row, key))
            # availability.json is an exact projection of the checked cycle.
            stored = json.loads((out / "cycle.json").read_bytes())
            (out / "availability.json").write_bytes(encode(stored["availability"]))
        return audit(doc, directory, witnesses=witnesses)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=ROOT)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--pack", type=Path, metavar="HELDOUT_DIRECTORY")
    choice.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify_archive(args.evidence)
    else:
        pack(args.evidence, args.pack, args.evidence / ARCHIVE)
