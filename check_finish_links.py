"""Reconcile complete finish links on each saved schedule and frozen shift.

This additional release check reads the matched experimental artifacts. It
does not reschedule jobs, change the frozen benchmark or revise its timers.
"""

import argparse
from collections import Counter
from dataclasses import replace
from itertools import groupby
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import audit_fleet
from benchmark import restore
import fleet_source
from fleet_intake import read, require
from fleet_release import ARCHIVE, check_artifact, extract
from fleet_source import CAL, ZONE
import forward_audit
import forward_source
from refresh import Store
from shift_cycle import restore as thaw
from whole_soi import check_schedule


def shift_links(case, proposal, frozen):
    """Only openings, validation appointments and booked SOIs can be on the board."""
    require(frozen.source.at == case.cutoff, "Different physical cutoff")
    visits = {
        (event.baseline, event.phase): key
        for key, event in (
            case.inspections.activities.items() if case.inspections else ()
        )
        if event.phase in ("opening", "revalidation")
    }
    entries = [(a.job, a) for a in frozen.assignments]
    for appointment in frozen.appointments:
        a = appointment.assignment
        require((a.job, appointment.phase) in visits, "Unknown inspection appointment")
        entries.append((visits[a.job, appointment.phase], a))
    starts = {b.key: b for b in proposal.work if b.start < frozen.until}
    firm = []
    for key, a in entries:
        require(key in starts, "Missing frozen assignment in forecast")
        b = starts[key]
        job = case.jobs[key]
        require(
            (a.start, a.end, a.crew, a.aircraft)
            == (b.start, b.start + job.minutes, b.crew, job.aircraft),
            "Frozen assignment differs from full booking",
        )
        firm.append(b)
    return check_schedule(case, replace(proposal, work=firm))


def study(home):
    archived = not (home / "report.json").is_file()
    report = next(
        (
            home / name
            for name in ("report.json", "heldout.json", "fleet-heldout.json")
            if (home / name).is_file()
        ),
        None,
    )
    require(report is not None, "Expected a study directory or a held-out archive")
    doc = json.loads(report.read_bytes())
    forward = doc["scenario"] == "synthetic-arrival-outlook"
    (forward_audit if forward else audit_fleet).audit(doc)
    if archived:
        require(
            doc["suite"] == "heldout" and doc["matrix"] == "methods",
            "Expected held-out method archive",
        )
    result = Counter()
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "source" if archived else home / "source"
        if archived:
            source = forward_source if forward else fleet_source
            require(
                source.capture(root, doc["size"], doc["suite"]) == doc["source"],
                "Different source",
            )
        for scene, rows in groupby(doc["rows"], key=lambda r: r["scene"]):
            sample = (forward_source.read if forward else read)(
                root, Store(CAL, zone=ZONE), scene, doc["source"], "full"
            )
            physical = sample.view.physical if forward else sample.case
            for row in rows:

                def artifact(key):
                    if archived:
                        return extract(home / ARCHIVE, row, key)
                    data = (home / scene / row["label_key"] / key).read_bytes()
                    check_artifact(row, key, data)
                    return data

                require(
                    row["inputs"]["normalized"] == sample.report["normalized"],
                    "Different normalized evidence",
                )
                forecast = restore(artifact("forecast.json"))
                frozen = thaw(artifact("dispatch.json"))
                result["forecast_links"] += check_schedule(physical, forecast)
                result["dispatch_links"] += shift_links(physical, forecast, frozen)
                result["bookings"] += len(forecast.work)
                result["assignments"] += len(frozen.assignments)
                result["appointments"] += len(frozen.appointments)
                result["plans"] += 1
    require(result["plans"] == len(doc["rows"]) > 0, "Missing plan")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "home",
        type=Path,
        nargs="+",
        help="One or more study suite or held-out evidence directories",
    )
    args = cli.parse_args()
    totals = Counter()
    for path in args.home:
        counts = study(path)
        print("PASS", path, json.dumps(dict(counts), sort_keys=True), flush=True)
        totals.update(counts)
    print("TOTAL", json.dumps(dict(totals), sort_keys=True))
