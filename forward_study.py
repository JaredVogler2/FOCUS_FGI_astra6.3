"""Serial ECD delivery measurements followed by offline physical reconstruction."""

import argparse
import json
from pathlib import Path
from time import perf_counter

from audit_fleet import check
from fleet_source import SUITES
from forward_audit import audit
from forward_benchmark import run, implementation
from forward_decision import decision, markdown, report
from workload import encode


def measured(folder, suite, *, refresh_method=None):
    """Audit the exact serialized record, matching the later independent replay."""
    result = run(folder, suite=suite, refresh_method=refresh_method)
    saved = json.loads((folder / "report.json").read_bytes())
    # In memory, e.g. Bound.aircraft is a tuple. The wire contract requires a
    # JSON array. Compare the entire payload before checking the wire format.
    check(encode(result) == encode(saved), "Forward report differs from measurement")
    check(
        saved["suite"] == suite
        and saved["refresh_method"] == refresh_method
        and saved["matrix"] == ("methods" if refresh_method is None else "refresh"),
        "Forward suite or matrix mismatch",
    )
    audit(saved)
    return saved


def replay(root, *, measure):
    started = perf_counter()
    if measure:
        root.mkdir(parents=True, exist_ok=False)
        docs = []
        for suite in SUITES:
            print("Measuring", suite, implementation(), flush=True)
            docs.append(measured(root / suite, suite))
        chosen = decision(docs)["selected"]
        print("Measuring matched refresh with", chosen, flush=True)
        measured(root / "refresh", "heldout", refresh_method=chosen)
    verified = []
    for key in [*SUITES, "refresh"]:
        folder = root / key
        doc = json.loads((folder / "report.json").read_bytes())
        check(
            doc["suite"] == ("heldout" if key == "refresh" else key), "Source mismatch"
        )
        print("Rechecking all files", folder, flush=True)
        audit(doc, folder, witnesses=True)
        verified.append(doc)
    verdict = report(verified[:-1], verified[-1])
    held = verified[list(SUITES).index("heldout")]
    output = {
        "decision.json": json.dumps(verdict, sort_keys=True, indent=2) + "\n",
        "FORWARD_DECISION.md": markdown(verdict, held),
    }
    for key, body in output.items():
        saved = root / key
        if measure:
            with saved.open("x", encoding="utf-8") as f:
                f.write(body)
        elif saved.exists():
            check(saved.read_text() == body, "Different saved decision")
    print(verdict["label"], verdict["selected"], verdict["coverage"], flush=True)
    print(
        "Whole study seconds including full physical rechecks",
        round(perf_counter() - started, 2),
    )
    return verdict


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--measure", type=Path, metavar="NEW_DIRECTORY")
    choice.add_argument("--verify", type=Path, metavar="STUDY_DIRECTORY")
    params = parser.parse_args()
    replay(params.measure or params.verify, measure=params.measure is not None)
