"""Verify three rotated browser trials and report matched readiness distributions."""

import argparse
import json
from pathlib import Path
from statistics import median

from audit_report import audit
from workload import SCENES


MODES = ("full", "delta", "reuse")
TIMES = ("pull_s", "file_s", "desktop_s", "board_s", "forecast_s")


def summarize(rows):
    def stats(key):
        samples = [r[key] for r in rows]
        return dict(min=min(samples), median=median(samples), max=max(samples))

    return dict(n=len(rows), **{k: stats(k) for k in TIMES})


def compare(reports):
    """Every mode must occur in every position once for each matched scenario."""
    if sorted(r.get("order_offset", 0) for r in reports) != [0, 1, 2]:
        raise ValueError("Expected exactly one trial at each offset")
    fingerprints = {}
    combined = []
    for report in reports:
        audit(report)
        if (
            report.get("shift_minutes") != 480
            or not report.get("display_check")
            or report["python"] != reports[0]["python"]
        ):
            raise ValueError("Incompatible series")
        rows = report["rows"]
        for i, scene in enumerate(SCENES):
            for position in range(3):
                r = rows[i * 3 + position]
                mode = MODES[(i + report.get("order_offset", 0) + position) % 3]
                if (r["scene"], r["mode"]) != (scene, mode) or "experience" not in r:
                    raise ValueError("Wrong execution order or missing labor evidence")
                evidence = {k: v for k, v in r.items() if k not in TIMES}
                if fingerprints.setdefault((scene, mode), evidence) != evidence:
                    raise ValueError(f"Divergent trial evidence for {scene} {mode}")
                combined.append(r | {"position": position + 1})

    ordinary = [r for r in combined if r["ordinary"]]
    return dict(
        trials=len(reports),
        paths=len(combined),
        matched=True,
        ordinary=summarize(ordinary),
        modes={m: summarize([r for r in ordinary if r["mode"] == m]) for m in MODES},
        positions={
            str(i): summarize([r for r in ordinary if r["position"] == i])
            for i in (1, 2, 3)
        },
        scenarios={
            scene: {
                m: summarize(
                    [r for r in combined if (r["scene"], r["mode"]) == (scene, m)]
                )
                for m in MODES
            }
            for scene in SCENES
        },
        in_cycle_fallback=summarize([r for r in ordinary if r["fallback"]]),
        initial=summarize([r for r in combined if r["scene"] == "initial"]),
        recovery=summarize([r for r in combined if r["scene"] == "recovery"]),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("reports", nargs=3, type=Path)
    cli.add_argument("--files", action="store_true")
    args = cli.parse_args()
    data = [json.loads(p.read_bytes()) for p in args.reports]
    if args.files:
        for report, path in zip(data, args.reports, strict=True):
            audit(report, path.parent)
    print(json.dumps(compare(data), indent=2))
