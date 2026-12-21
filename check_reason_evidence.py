"""Audit the six adjacent shift closes from published synthetic dispatch bytes.

Recompute every assignment outcome, standard minute and prerequisite signal
without the tracker, score or closure routines. Then exercise feedback on
every confirmed miss with an in-memory journal. Never write to a live log.
"""

import argparse
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from itertools import pairwise
import json

from fleet_claims import evaluate
from fleet_follow import context
from fleet_intake import require
from fleet_source import SCENES


def expected(first, second, jobs):
    """Use only the first assignment list and second snapshot facts."""
    start = first["source"]["at"]
    after = second["source"]
    stop = after["at"]
    require(start < stop == first["until"], "Missing adjacent cutoff")
    active = dict(after["open_work"])
    done = {r["job"]: r for r in after["done"]}
    require(not active.keys() & done.keys(), "Ambiguous open work")
    duties = {x["job"]: x for x in first["assignments"]}
    require(len(duties) == len(first["assignments"]), "Duplicate opening commitment")
    answers = {}
    for job, a in duties.items():
        proof = done.get(job)
        delay = []
        if active.get(job) == a["aircraft"]:
            outcome = "Still open"
            for link in jobs[job].parents:
                if link.kind not in {"FS", "AFTER"} or link.parent not in duties:
                    continue
                parent = duties[link.parent]
                found = done.get(link.parent)
                if active.get(link.parent) == parent["aircraft"] or (
                    found
                    and found["aircraft"] == parent["aircraft"]
                    and found["finished"] + link.lag > a["start"]
                ):
                    delay.append((link.parent, parent["team"]))
        elif (
            proof
            and proof["aircraft"] == a["aircraft"]
            and start < proof["finished"] <= proof["observed"] <= stop
        ):
            outcome = "Completed"
        else:
            outcome = "Unresolved"
        answers[job] = dict(
            outcome=outcome,
            minutes=(a["end"] - a["start"]) * len(a["crew"]),
            delayed=sorted(delay),
            team=a["team"],
        )
    return answers


def check_ledger(report, answers, cutoff):
    observed = {r["job"]: r for r in report["duties"]}
    require(
        len(observed) == len(report["duties"]) and observed.keys() == answers.keys(),
        "Opening work was added, duplicated or lost",
    )
    counts = Counter()
    for job, row in observed.items():
        wanted = answers[job]
        require(
            all(row[k] == wanted[k] for k in ("outcome", "minutes", "team"))
            and sorted((d["job"], d["team"]) for d in row["delayed"])
            == wanted["delayed"],
            "Wrong assignment status, effort, team or prerequisite",
        )
        counts["assignments"] += 1
        counts["minutes"] += row["minutes"]
        if row["outcome"] == "Still open":
            counts["missed"] += 1
            counts["signals"] += int(bool(row["delayed"]))
            require(
                row["capture"] == dict(at=cutoff, fact="SOI remained open at close"),
                "Lost automatic closing record",
            )
        else:
            require("capture" not in row and "reason_status" not in row, "False miss")
            if row["outcome"] == "Completed":
                counts["earned"] += row["minutes"]
                counts["completed"] += 1
            else:
                counts["unresolved"] += 1
    raw = report["score"]["raw"]
    score = None
    if counts["minutes"] and not counts["unresolved"]:
        score = float(
            (Decimal(100 * counts["earned"]) / counts["minutes"]).quantize(
                Decimal("0.1"), rounding=ROUND_HALF_UP
            )
        )
    require(
        (raw["B"], raw["P"], raw["E"], raw["score"])
        == (
            counts["minutes"],
            None if counts["unresolved"] else counts["earned"],
            0,
            score,
        )
        and raw == report["score"]["adjusted"],
        "Reported feedback affected production or the denominator",
    )
    require(
        counts["missed"] == report["miss_census"]["missed"]
        and counts["unresolved"] == report["miss_census"]["unresolved"],
        "Inconsistent miss census",
    )
    return counts


def log_all(report):
    """Include a second observation and all desk confirmations on each report."""
    events, expected_routes = [], {}
    for item in report["duties"]:
        if item["outcome"] != "Still open":
            continue
        kind = ("missing", "material", "search")[len(expected_routes) % 3]
        desks = (
            ["Manufacturing engineering", "Industrial engineering"]
            if kind == "missing"
            else ["Fulfillment"]
        )
        key = len(events) + 1
        expected_routes[key] = desks
        events.append(
            dict(
                action="report",
                opening=report["opening"],
                plan=report["opening_id"],
                job=item["job"],
                cause=kind,
                reference="",
                by="Assigned mechanic",
                person=item["bemsids"][0],
                observed_minute=0,
                at=report["opening"],
                note="Synthetic at opening",
            )
        )
        events.append(
            dict(
                action="observe",
                id=key,
                by="Shift lead",
                observed_minute=479,
                at=report["opening"],
                note="Synthetic follow-up",
                **({"release": "partial"} if kind == "missing" else {}),
            )
        )
        for desk in desks:
            events.append(
                dict(
                    action="confirm",
                    id=key,
                    by=desk,
                    note="Synthetic confirmation",
                    at=report["opening"],
                )
            )
    return events, expected_routes


def audit(model, timeline):
    totals = Counter()
    for before, after in pairwise(SCENES):
        first, second = [model.artifact(k, "dispatch.json") for k in (before, after)]
        truth = expected(
            json.loads(first), json.loads(second), context(model, before).case.jobs
        )
        cutoff = model.row(after)["cutoff"]
        params = dict(
            timeline=timeline,
            scene=after,
            plan_id=model.row(after)["plan_id"],
            opening=before,
        )
        base = evaluate(model, params, [], hosted=False)
        counts = check_ledger(base, truth, cutoff)
        require(
            base["miss_census"]["signal"] == counts["signals"]
            and base["miss_census"]["needed"] == counts["missed"] - counts["signals"],
            "Invented manual report",
        )
        for team in {a["team"] for a in truth.values()}:
            members = {k: r for k, r in truth.items() if r["team"] == team}
            scoped = evaluate(
                model, params | dict(level="team", unit=team), [], hosted=False
            )
            check_ledger(scoped, members, cutoff)
        events, routes = log_all(base)
        exercised = evaluate(model, params, events, hosted=False)
        require(
            check_ledger(exercised, truth, cutoff) == counts
            and exercised["version"] == len(events)
            and len(exercised["cases"]) == len(routes) == counts["missed"]
            and exercised["miss_census"]["both"] == counts["signals"]
            and exercised["miss_census"]["reported"]
            == counts["missed"] - counts["signals"]
            and all(
                case["routed_to"] == routes[case["id"]]
                and case["status"] == "Feedback only"
                and not case["relieved"]
                and len(case["observations"]) == 2
                for case in exercised["cases"]
            )
            and all(
                len(d["reports"]) == int(d["outcome"] == "Still open")
                for d in exercised["duties"]
            ),
            "Missing feedback, duplicate miss or incorrect desk",
        )
        period = {k: v for k, v in params.items() if k != "opening"} | dict(
            performance=dict(period="shift", opening=before)
        )
        missing_minutes = sum(
            a["minutes"] for a in truth.values() if a["outcome"] == "Still open"
        )
        for evidence, written, minutes in (
            ([], 0, missing_minutes),
            (events, len(routes), 0),
        ):
            readback = evaluate(model, period, evidence, hosted=False)
            h = readback["handoff"]
            require(
                len(h["shifts"]) == 1
                and h["shifts"][0]["plan_id"] == base["opening_id"]
                and h["reported"] == written
                and h["missed"] == counts["missed"]
                and h["unresolved"] == counts["unresolved"]
                and h["automatic_only"] == counts["missed"] - written
                and h["automatic_only_minutes"] == minutes
                and readback["raw"] == readback["adjusted"],
                "Wrong missed work after shift report",
            )
        require(
            first == model.artifact(before, "dispatch.json")
            and second == model.artifact(after, "dispatch.json"),
            "Changed dispatch",
        )
        counts["events"] = len(events)
        totals.update(counts)
        print("PASS", timeline, before, after, json.dumps(counts, sort_keys=True))
    scene = SCENES[-1]
    open_shift = evaluate(
        model,
        dict(
            timeline=timeline,
            scene=scene,
            opening=scene,
            plan_id=model.row(scene)["plan_id"],
        ),
        [],
        hosted=False,
    )
    require(
        open_shift["score"] is None and open_shift["miss_census"] is None,
        "Premature close",
    )
    period = dict(
        timeline=timeline,
        scene=scene,
        plan_id=model.row(scene)["plan_id"],
        performance=dict(
            period="range",
            start=model.row(SCENES[0])["credit"]["credit_date"],
            end=model.row(SCENES[-2])["credit"]["credit_date"],
        ),
    )
    span = evaluate(model, period, [], hosted=False)["handoff"]
    require(
        [x["scene"] for x in span["shifts"]] == list(SCENES[:-1])
        and span["automatic_only"] == span["missed"] == totals["missed"]
        and span["unresolved"] == totals["unresolved"],
        "Wrong across-shift handoff",
    )
    print("TOTAL", timeline, json.dumps(totals, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--control", action="store_true", help="Audit the arrivals-only replay"
    )
    if parser.parse_args().control:
        from fleet_release import replay

        audit(replay(), "economics")
    else:
        from forward_release import replay

        audit(replay(), "outlook")
