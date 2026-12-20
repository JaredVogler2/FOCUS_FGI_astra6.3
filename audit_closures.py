"""Independently recheck shift deltas from synthetic 50k source events and saved boards."""

import argparse
import json
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from xml.etree.ElementTree import fromstring

from reference_view import ReferenceView
from workload import SCENES, digest


def source(home, scene):
    # Read the simulator event shards directly. Ignore candidate bookings here.
    cut, shards = json.loads((home / "source" / scene).read_bytes())
    status = {}
    for aircraft, sha in shards.items():
        payload = (home / "source" / sha).read_bytes()
        if digest(payload) != sha:
            raise ValueError("Shard changed")
        _, events = json.loads(payload)
        for at, _, kind, k in sorted(events):
            if at <= cut and kind in ("open_job", "complete_job"):
                status[k] = (aircraft, at if kind == "complete_job" else None)
    return cut, status


def board_assignments(data):
    """Use only the rendered table body to recover the original cut's assignments."""
    table = fromstring(data[data.index(b"<tbody>") : data.index(b"</tbody>") + 8])
    rows = {}
    for row in table.findall("tr"):
        start, end, aircraft, soi, _, crew, _, _, lock = [
            c.text or "" for c in row.findall("td")
        ]
        if soi in rows or lock not in ("", "Yes"):
            raise ValueError("Invalid protected flag or duplicate SOI")
        rows[soi] = (start, end, aircraft, crew, lock == "Yes")
    return rows


def check(report, prior, after, case, board):
    """Check each SOI against the raw event census and original standard effort."""
    t0, opening = prior
    t1, current = after
    earned = minutes = plan = protected = 0
    if digest(board) != case["board"]:
        raise ValueError("Board changed")
    original = board_assignments(board)
    seen = set()

    def stamp(m):
        return datetime.fromtimestamp(m * 60, timezone.utc).isoformat(
            timespec="minutes"
        )

    if (report["start"], report["end"]) != (stamp(t0), stamp(t1)):
        raise ValueError("Wrong shift")
    if "shift" in case:
        moment = datetime.fromtimestamp(t0 * 60, timezone.utc)
        number = {6: 1, 14: 2, 22: 3}[moment.hour]
        credited = moment.date() + timedelta(days=int(number == 3))
        if (
            t1 - t0 != 480
            or report.get("shift_number") != number
            or report.get("credit_date") != credited.isoformat()
        ):
            raise ValueError("Incorrect performance credit date")
    for row in report["outcomes"]:
        k = row["soi"]
        if k in seen or k not in opening or opening[k] != (row["aircraft"], None):
            raise ValueError("Invalid opening SOI")
        assignment = (
            row["start"][:16].replace("T", " "),
            row["end"][:16].replace("T", " "),
            row["aircraft"],
            ", ".join(person + " (" + row["team"] + ")" for person in row["crew"]),
            row["protected"],
        )
        if row["job"] != k or original.get(k) != assignment:
            raise ValueError("Frozen assignment and original lead board differ")
        seen.add(k)
        a, finished = current[k]
        # Reference jobs are 45-minute inspections or 90-minute work with one or two people.
        n = int(k.split("-")[1])
        effort = (45 if n % 20 == 19 else 90) * (
            2 if n % 97 == 4 and n % 20 != 19 else 1
        )
        if a != row["aircraft"] or effort != row["minutes"]:
            raise ValueError("Identity or standard minutes")
        plan += effort
        if finished is None:
            if row["state"] != "Still open" or row["finished"] or row["observed"]:
                raise ValueError("Open job credited")
        else:
            if (
                not t0 < finished <= t1
                or row["state"] != "Completed"
                or row["finished"] != stamp(finished)
                or row["observed"] != stamp(t1)
            ):
                raise ValueError("Completion mismatch")
            earned += 1
            minutes += effort
            protected += int(row["protected"])
    extras = sorted(
        k
        for k, (_, t) in current.items()
        if t is not None and t0 < t <= t1 and k not in seen
    )
    score = float(
        (Decimal(100 * minutes) / plan).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    )
    expected = dict(
        earned=earned,
        planned=len(seen),
        still_open=len(seen) - earned,
        unresolved=0,
        score=score,
        earned_minutes=minutes,
        planned_minutes=plan,
        protected_earned=protected,
        unplanned=extras,
        new_open=[],
    )
    if (
        seen != set(original)
        or len(seen) != case["next_shift"]
        or protected != case["protected"]
        or report["board"] != case["board"]
        or any(report[k] != v for k, v in expected.items())
    ):
        raise ValueError("Closeout totals disagree with independent source evidence")
    return (
        {
            k: report[k]
            for k in (
                "scene",
                "previous_scene",
                "plan_id",
                "next_plan_id",
                "board",
                "earned",
                "planned",
                "still_open",
                "unresolved",
                "earned_minutes",
                "planned_minutes",
                "protected_earned",
                "score",
            )
        }
        | {"other_completions": len(extras)}
        | (
            {k: report[k] for k in ("credit_date", "shift_number")}
            if "shift" in case
            else {}
        )
    )


def audit_closures(home):
    view = ReferenceView(home)
    prior = source(home, SCENES[0])
    rows = []
    for scene in SCENES[1:]:
        after = source(home, scene)
        report = view.closure(scene)
        if rows and rows[-1]["next_plan_id"] != report["plan_id"]:
            raise ValueError("Broken plan link")
        receipt = next(
            r
            for r in view.report["rows"]
            if r["scene"] == report["previous_scene"] and r["mode"] == "full"
        )
        board = (home / report["previous_scene"] / "full" / "lead.html").read_bytes()
        rows.append(check(report, prior, after, receipt, board))
        prior = after
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("home", type=Path)
    print(json.dumps(audit_closures(parser.parse_args().home), indent=2))
