"""Reconstruct conservative integer bounds for every priced ECD schedule."""

import argparse
import json
from pathlib import Path

from audit_fleet import check
from fleet_limits import join
from fleet_quality import load, reconstruct_cases, table
from fleet_source import CAL, SUITES, ZONE
from forward_audit import audit
from forward_decision import ROOT, read as reports, report
from forward_source import read, capture
from refresh import Store
from workload import digest, encode


def reconstruct(doc, method, *, stored=None):
    audit(doc)

    def case_at(root, scene, row):
        sample = read(root, Store(CAL, zone=ZONE), scene, doc["source"], "full")
        check(
            sample.report["normalized"] == row["inputs"]["normalized"],
            "Wrong ECD projection",
        )
        return sample.view.expected

    return reconstruct_cases(
        doc, method, doc["scenes"], capture, case_at, stored=stored
    )


def claims(doc, method, proof):
    """Bind the prechecked table to its source and price census before display."""
    check(
        proof["suite"] == doc["suite"]
        and proof["method"] == method
        and proof["trade"] == "work"
        and proof["receipts"] == digest(encode(doc)),
        "Wrong ECD study receipt",
    )
    return join(doc["rows"], method, proof["items"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--build", choices=tuple(SUITES))
    mode.add_argument(
        "--pilot",
        action="store_true",
        help="Recheck the two archived 9,000-job exercises",
    )
    parser.add_argument("--evidence", type=Path, default=ROOT)
    args = parser.parse_args()
    if args.pilot:
        for name in ("pilot", "mobile-smoke"):
            doc = load(args.evidence.parent / f"forward-{name}.json")
            proposed = reconstruct(doc, "restart")
            for scene, limit in claims(doc, "restart", proposed).items():
                print(
                    name, scene, limit["lower"], limit["upper_bp"], limit["captured_bp"]
                )
            reconstruct(doc, "restart", stored=proposed)
            print("PASS certificate", name)
        return
    docs, refresh = reports(args.evidence)
    verdict = report(docs, refresh)
    check(
        verdict == load(args.evidence / "decision.json"), "Changed economic selection"
    )
    method = verdict["selected"]
    if args.build:
        item = next(d for d in docs if d["suite"] == args.build)
        proof = reconstruct(item, method)
        claims(item, method, proof)
        print(json.dumps(proof, indent=2, sort_keys=True))
    else:
        checked = []
        for doc in docs:
            proof = load(args.evidence / f"prices-{doc['suite']}.json")
            claims(doc, method, proof)
            checked.append(reconstruct(doc, method, stored=proof))
        print(table(checked, forward=True), end="")


if __name__ == "__main__":
    main()
