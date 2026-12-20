"""Compare complete matched 50k runs with and without the secondary crew preference."""

import argparse
import json
from pathlib import Path

from audit_report import audit
from benchmark import restore
from workload import SCENES, Calendar, protected


def compare_runs(control, alternative):
    reports = []
    for home in (control, alternative):
        report = json.loads((home / "report.json").read_bytes())
        audit(report, home)
        reports.append({r["scene"]: r for r in report["rows"] if r["mode"] == "full"})
    results = []
    for i, scene in enumerate(SCENES):
        before, after = [r[scene] for r in reports]
        calendar = Calendar(before.get("shift", {}).get("minutes", 720))
        if (
            before.get("shift") != after.get("shift")
            or "experience" in before
            or "experience" not in after
            or any(
                before[key] != after[key]
                for key in (
                    "source",
                    "decisions",
                    "open",
                    "planned",
                    "covered",
                    "penalty",
                    "blocked",
                    "protected",
                )
            )
        ):
            raise ValueError("Unmatched reference controls")
        left, right = [
            restore((path / scene / "full" / "forecast.json").read_bytes())
            for path in (control, alternative)
        ]
        if (
            left.blocked != right.blocked
            or left.finish != right.finish
            or left.penalties != right.penalties
        ):
            raise ValueError("Changed outcome")
        start, _ = json.loads((control / "source" / scene).read_bytes())
        changes = 0
        for a, b in zip(left.work, right.work, strict=True):
            if a.key != b.key or a.start != b.start:
                raise ValueError("Changed task or time")
            if a.crew != b.crew:
                if b.start >= start + calendar.value:
                    raise ValueError("Changed a forecast crew outside the lead shift")
                changes += 1
        if (
            not set(protected(50000, i, calendar)).issubset(right.work)
            or changes != after["experience"]["changed"]
        ):
            raise ValueError("Crew or lock discrepancy")
        results.append(
            dict(
                scene=scene,
                compared=len(left.work),
                crew_changes=changes,
                slot_changes=0,
                protected_changes=0,
                finish_changes=0,
                penalty_changes=0,
            )
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("control", type=Path)
    parser.add_argument("alternative", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare_runs(args.control, args.alternative), indent=2))
