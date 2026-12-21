"""Run or independently verify the complete synthetic five-method study.

No network source, deployment or paid services. Each cycle owns its clock.
Run in a fresh output folder. Rechecks neither remeasure time nor run a solver.
"""

import argparse
import json
from pathlib import Path
from time import perf_counter

from audit_fleet import audit
from fleet_benchmark import run, implementation, METHODS
from fleet_decision import decision
from fleet_evaluation import evaluate, tables
from fleet_intake import require
from fleet_source import SUITES


def inputs(folder, suite, *, verify_files):
    data = json.loads((folder / "report.json").read_bytes())
    require(
        data["suite"] == suite and data["implementation"] == implementation(),
        "Mismatched study directory",
    )
    print(
        "Rechecking all files" if verify_files else "Checking receipts",
        folder,
        flush=True,
    )
    audit(data, folder if verify_files else None, witnesses=verify_files)
    return data


def replay(root, *, measure):
    """Use one serial timing lane, then reconstruct every schedule off the clock."""
    start = perf_counter()
    if measure:
        root.mkdir(parents=True, exist_ok=False)
        docs = []
        for index, suite in enumerate(SUITES):
            folder = root / suite
            print(
                "Measuring",
                suite,
                "with frozen implementation",
                implementation(),
                flush=True,
            )
            run(folder, size=50_000, suite=suite, offset=index % len(METHODS))
            docs.append(inputs(folder, suite, verify_files=False))
        choice = decision(docs)["selected"]
        print("Measuring matched refresh with", choice, flush=True)
        run(
            root / "refresh",
            size=50_000,
            suite="heldout",
            matrix="refresh",
            refresh_method=choice,
        )
    # Never write a final selection if a physical recheck fails, even on a
    # method which the economic gate did not choose.
    docs = [inputs(root / s, s, verify_files=True) for s in SUITES]
    verdict = decision(docs)
    control = inputs(root / "refresh", "heldout", verify_files=True)
    summary = evaluate(docs, control)
    output = {
        "fleet-decision.json": json.dumps(verdict, sort_keys=True, indent=2) + "\n",
        "fleet-evaluation.json": json.dumps(summary, sort_keys=True, indent=2) + "\n",
        "FLEET_DECISION.md": tables(docs, verdict, summary),
    }
    for name, body in output.items():
        dest = root / name
        if measure:
            with dest.open("x", encoding="utf-8") as f:
                f.write(body)
        elif dest.exists():
            require(dest.read_text() == body, "Saved study outcome changed")
    print(
        verdict["label"], verdict["selected"], summary["delivery_summary"], flush=True
    )
    print(
        f"Whole study including offline audits completed in {perf_counter() - start:.1f} s"
    )
    return verdict, summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--measure", type=Path, metavar="NEW_DIRECTORY")
    mode.add_argument("--verify", type=Path, metavar="STUDY_DIRECTORY")
    args = parser.parse_args()
    replay(args.measure or args.verify, measure=args.measure is not None)
