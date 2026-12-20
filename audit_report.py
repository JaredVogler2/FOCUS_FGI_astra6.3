"""Recheck a completed 50k report, optionally against the actual local files."""

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from workload import SCENES, digest


def audit(report, home=None):
    rows = report["rows"]
    modes = ("full", "delta", "reuse")

    def require(ok, message):
        if not ok:
            raise ValueError(message)

    require(report["size"] == 50000 and len(rows) == 21, "reference dimensions")
    if "shift_minutes" in report or any("shift" in r for r in rows):
        require(report.get("shift_minutes") == 480, "unexpected shift calendar")
        first = datetime(2031, 1, 1, 14, tzinfo=timezone.utc)
        for r in rows:
            require(r["scene"] in SCENES and "shift" in r, "missing shift")
            start = first + timedelta(hours=8 * SCENES.index(r["scene"]))
            number = {6: 1, 14: 2, 22: 3}[start.hour]
            day = start.date() + timedelta(days=int(number == 3))
            s = r["shift"]
            require(
                s["minutes"] == 480
                and s["opening"] == start.isoformat(timespec="minutes")
                and s["shift_number"] == number
                and s["credit_date"] == day.isoformat()
                and r["next_shift"] <= s["peak_credited_day"] <= r["planned"],
                "incorrect shift attribution",
            )
            if home:
                actual = json.loads((home / "source" / r["scene"]).read_bytes())[0]
                require(actual * 60 == start.timestamp(), "wrong cutoff")
    controls = {
        "mode",
        "fetched",
        "reused",
        "pull_s",
        "board_s",
        "forecast_s",
        "fallback",
    }
    if any("experience" in r for r in rows):
        require(all("experience" in r for r in rows), "missing experience check")
        require(len({r["experience"]["labor"] for r in rows}) == 1, "unmatched labor")
        if home:
            require(
                digest((home / "source" / "labor.json").read_bytes())
                == rows[0]["experience"]["labor"],
                "labor source hash",
            )
        for r in rows:
            e = r["experience"]
            require(
                e["unchanged_schedule"] is True
                and e["threshold"] == 90
                and e["transactions"] > 0
                and e["critical"] + e["development"]
                == e["changed"]
                <= r["next_shift"] - r["protected"],
                "assignment preference",
            )
    for scene, coverage in zip(SCENES, [30, 29, 29, 28, 30, 29, 29], strict=True):
        group = [r for r in rows if r["scene"] == scene]
        require(
            len(group) == 3 and {r["mode"] for r in group} == set(modes), "missing path"
        )
        reference = {k: v for k, v in group[0].items() if k not in controls}
        for r in group:
            mode = r["mode"]
            require(
                {k: v for k, v in r.items() if k not in controls} == reference,
                "decision or reporting divergence",
            )
            require(
                r["verified"] and r["eligible"] == 30 and r["covered"] == coverage,
                "verification or coverage",
            )
            require(
                r["planned"] + sum(r["blocked"].values())
                == r["open"]
                == r["baseline"] + r["rework"],
                "work conservation",
            )
            require((r["penalty"] is None) == (coverage < 30), "unknown cost")
            if coverage == 30:
                require(
                    r["penalty"] == r["known_subtotal"] <= r["count_first_penalty"],
                    "economic regression",
                )
            if scene == "initial":
                require((r["baseline"], r["rework"]) == (30000, 20000), "mix")
            else:
                require(r["churn"]["kept"] >= 8, "protected churn")
            require(r["protected"] == 8 and r["next_shift"] >= 8, "protection")
            require(0 <= r["pull_s"] <= r["board_s"] <= r["forecast_s"], "timer order")
            ordinary = scene not in ("initial", "recovery")
            require(r["ordinary"] == ordinary, "cycle classification")
            if ordinary:
                require(r["within_900s"] and r["board_s"] <= 900, "late board")
            require(
                r["fallback"] == (mode != "full" and scene == "fallback"), "fallback"
            )
            if mode == "full" or scene in ("initial", "fallback", "recovery"):
                require(r["fetched"] == 30, "incomplete rebuild")
            if scene in ("quiet", "late") and mode == "reuse":
                require(r["reused"] > 0, "no reuse")
            if home:
                for k, path in [
                    ("source", home / "source" / scene),
                    ("board", home / scene / mode / "lead.html"),
                    ("forecast", home / scene / mode / "forecast.json"),
                ]:
                    require(digest(path.read_bytes()) == r[k], "artifact mismatch")
    return max(r["board_s"] for r in rows if r["ordinary"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--files", action="store_true")
    args = parser.parse_args()
    worst = audit(
        json.loads(args.report.read_bytes()), args.report.parent if args.files else None
    )
    print(f"21 matched reference paths. Worst ordinary board {worst:.4f} s.")
