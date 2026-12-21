"""Check a completed application traversal against its benchmark and role evidence."""

import argparse
import json
from math import isfinite
from pathlib import Path

from audit_report import audit
from operations import snapshot
from workload import SCENES, digest, encode


def role_evidence():
    """Rebuild the expected full CSV as the browser's CSV reader would see it."""
    data = snapshot()
    plan = data["frozen"]
    jobs = [j for j in data["jobs"] if j["status"] == "This shift"]
    rows = [
        {
            "SOI": j["soi"],
            "Line number": j["line_number"],
            "Credit date": plan["credit_date"],
            "Shift": str(plan["shift_number"]),
            "Frozen plan ID": plan["id"],
            "Title": j["title"],
            "Aircraft": j["aircraft"],
            "Team": j["team"],
            "BEMSID": "; ".join(j["bemsids"]),
            "Superintendent position": j["superintendent"],
            "MBU": j["mbu"],
            "Status": j["status"],
            "UTC start": j["start"],
            "UTC finish": j["end"],
            "Crew": "; ".join(j["crew"]),
            "Protected": str(j["protected"]).lower(),
            "Reason": j["reason"] or "",
            "Revision": data["revision"],
        }
        for j in sorted(jobs, key=lambda item: item["start"])
    ]
    if len(rows) != 52 or len(plan["assignments"]) != 52:
        raise ValueError("Unexpected role exercise")
    return dict(plan_id=plan["id"], rows=len(rows), export=digest(encode(rows)))


def inspection_rows():
    """Expected contractual CSV cells at the partial-write-up cutoff."""
    from inspection_view import view

    packet = view("second", 0)
    rows = []
    for a in packet["assignments"] + packet["appointments"]:
        phase = a.get("phase")
        activity = (
            "Open inspection"
            if phase == "opening"
            else "Revalidation"
            if phase
            else "Protected"
            if a["protected"]
            else "CI rework"
        )
        rows.append(
            [
                packet["plan_id"],
                packet["cutoff"],
                a["soi"],
                a["aircraft"],
                a["line_number"],
                activity,
                a["start"],
                a["end"],
                " / ".join(a["crew"]),
                " / ".join(a["bemsids"]),
                packet["asof"],
                "Scheduled" if phase else a["state"],
                "false" if phase else "true",
            ]
        )
    if (
        len(rows) != 8
        or len(packet["appointments"]) != 1
        or len(packet["assignments"]) != 7
    ):
        raise ValueError("Wrong partial-write-up inspection plan")
    return sorted(rows, key=lambda r: (r[6], r[2]))


def check(raw_report, receipt, home=None):
    """Validate the reported sequence, counts, costs, clocks and client cell evidence."""

    def require(ok, reason):
        if not ok:
            raise ValueError(reason)

    def elapsed(value):
        require(
            type(value) in (int, float) and isfinite(value) and value > 0,
            "Invalid elapsed time",
        )
        return value

    require(receipt["report"] == digest(raw_report), "Different benchmark report")
    report = json.loads(raw_report)
    inspections = report.get("scenario") == "inspection-reserve"
    if inspections:
        from check_inspection_scale import audit as verify_ci

        worst = verify_ci(report, home)
    else:
        worst = audit(report, home)
    rows = report["rows"]
    require(
        report.get("display_check") == "chromium-desktop-and-phone"
        and report.get("shift_minutes") == 480
        and all("experience" in row for row in rows)
        and receipt["paths"] == len(rows) == 21
        and receipt["worst_ordinary_s"] == worst,
        "Benchmark mismatch",
    )
    first = {r["scene"]: r for r in rows if r["mode"] == "full"}
    previous = elapsed(receipt["benchmark_done_s"])
    # All paths run serially. Only allow for four-place rounding at both levels.
    lower_bound = sum(elapsed(r["forecast_s"]) for r in rows)
    require(previous + (len(rows) + 1) * 0.00005 >= lower_bound, "Missing path time")
    expected = role_evidence()
    for client, width in (("desktop", 1440), ("phone", 390)):
        layout = receipt[client]
        require(layout["width"] == width, "Wrong viewport")
        require(layout["dispatch"] == expected, "Wrong plan or dispatch export")
        if inspections:
            require(
                layout["inspection_export"] == digest(encode(inspection_rows())),
                "Wrong inspection dispatch export",
            )
        require(previous < elapsed(layout["role_s"]), "Missing role display time")
        previous = layout["role_s"]
        require(len(layout["boards"]) == len(SCENES), "Missing board")
        for scene, item in zip(SCENES, layout["boards"], strict=True):
            ref = first[scene]
            require(
                item["scene"] == scene
                and ref["next_shift"] == 365
                and item["rows"]
                == ref["next_shift"]
                + (ref["inspections"]["appointments"] if inspections else 0)
                and (
                    not inspections or item["plan_id"] == ref["inspections"]["plan_id"]
                )
                and item["cells"] == ref["rendered"]["cells"],
                "Wrong board, assignment count or cells",
            )
            require(previous < elapsed(item["elapsed_s"]), "Board clock out of order")
            previous = item["elapsed_s"]
    require(
        previous
        <= elapsed(receipt["complete_s"])
        <= elapsed(receipt["charged_s"])
        <= 900
        and receipt["within_900s"] is True,
        "Incomplete or late application traversal",
    )
    return receipt["charged_s"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("report", type=Path)
    cli.add_argument("receipt", type=Path)
    cli.add_argument("--files", action="store_true")
    args = cli.parse_args()
    total = check(
        args.report.read_bytes(),
        json.loads(args.receipt.read_bytes()),
        args.report.parent if args.files else None,
    )
    print(
        f"PASS all 21 paths, two role exports and 14 complete boards in {total:.4f} s"
    )
