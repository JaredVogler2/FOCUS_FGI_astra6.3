"""Continue an interrupted, serial forward study only at a suite boundary.

Run with PYTHONPATH pointing to the original clean measurement checkout.
This orchestration layer never runs a partial family, joins timings from
different runs of a family, replaces results, or approves a final selection.
Always run the full physical file audit separately after measurement.
"""

import argparse
import json
from pathlib import Path
import subprocess

from audit_fleet import check
import forward_study as driver
from forward_decision import decision
from workload import encode


def prefix(root, revision):
    """Accept a contiguous prefix of complete, committed experiments only."""
    suites = list(driver.SUITES)
    present = {p.name for p in root.iterdir()}
    keys = suites[: len(present)]
    check(keys and set(keys) == present, "Expected only completed leading suites")
    docs = []
    for key in keys:
        folder = root / key
        check(
            folder.is_dir()
            and not folder.is_symlink()
            and (folder / "report.json").is_file()
            and not (folder / "failure.json").exists(),
            "Preserve the interrupted suite outside the study before continuing",
        )
        doc = json.loads((folder / "report.json").read_bytes())
        check(
            doc["suite"] == key
            and doc["git"] == revision
            and doc["size"] == 50000
            and doc["matrix"] == "methods"
            and doc["refresh_method"] is None
            and doc["implementation"] == driver.implementation(),
            "Incomplete or mismatched measurement",
        )
        check(
            (folder / "completed.json").read_bytes() == encode(doc)
            and (folder / "settings.json").read_bytes()
            == encode({k: v for k, v in doc.items() if k != "rows"}),
            "Changed completed report or settings",
        )
        driver.audit(doc)
        docs.append(doc)
    return docs


def resume(root):
    home = Path(driver.__file__).resolve().parent

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=home, text=True).strip()

    revision = git("rev-parse", "HEAD")
    check(not git("status", "--porcelain"), "Use the clean registered checkout")
    docs = prefix(root, revision)
    print("Continuing", revision, "after", [d["suite"] for d in docs], flush=True)
    for key in list(driver.SUITES)[len(docs) :]:
        print("Measuring", key, driver.implementation(), flush=True)
        docs.append(driver.measured(root / key, key))
    chosen = decision(docs)["selected"]
    print("Measuring matched refresh with", chosen, flush=True)
    driver.measured(root / "refresh", "heldout", refresh_method=chosen)
    check(
        git("rev-parse", "HEAD") == revision and not git("status", "--porcelain"),
        "Measurement checkout changed",
    )
    print("Measurements complete. Full physical audit required.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    resume(parser.parse_args().study)
