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
from workload import encode


def load(home):
    doc = json.loads((home / "heldout.json").read_bytes())
    check(
        doc["matrix"] == "methods" and doc["suite"] == "heldout",
        "Expected matched heldout study",
    )
    audit(doc)
    return doc


def pack(home, run, target):
    pack_report(load(home), run, target)


def verify_archive(home=ROOT, *, witnesses=True):
    doc = load(home)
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
