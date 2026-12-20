"""Independently reconcile synthetic pull and reuse claims with each raw source cut."""

import argparse
from datetime import date, datetime, timezone
import json
from pathlib import Path
from re import fullmatch

from workload import SCENES, digest


def census(root, scene, previous):
    """Read all aircraft, without the cache, scope fold or solver."""
    manifest = (root / scene).read_bytes()
    cut, names = json.loads(manifest)
    old_cut, old_names = previous
    if set(names) != {f"A{i:02}" for i in range(30)}:
        raise ValueError("Incomplete source fleet")
    if old_cut is not None and cut <= old_cut:
        raise ValueError("Non-increasing cutoff")
    day = datetime.fromtimestamp(cut * 60, timezone.utc).date()
    changed = safe = eligible = total = rework = held = 0
    ordered = set()
    identity = set()
    for aircraft, name in names.items():
        if not fullmatch("[0-9a-f]{64}", name):
            raise ValueError("Invalid source address")
        data = (root / name).read_bytes()
        if digest(data) != name:
            raise ValueError("Source content mismatch")
        rows, history = json.loads(data)
        kinds = {row[0]: row[1] for row in rows}
        if len(kinds) != len(rows) or identity.intersection(kinds):
            raise ValueError("Duplicate SOI")
        identity.update(kinds)
        if name != old_names.get(aircraft):
            changed += 1
        elif old_cut // 1440 == cut // 1440 and not any(
            old_cut < e[0] <= cut for e in history
        ):
            safe += 1
        latest = {}
        stops = {}
        goal = None
        for at, sequence, kind, value in sorted(history):
            if at > cut:
                break
            key = (at, sequence)
            if key in ordered:
                raise ValueError("Ambiguous input order")
            ordered.add(key)
            if kind == "scheduled_date":
                goal = date.fromisoformat(value) if value else None
            elif kind in ("open_job", "complete_job"):
                if value not in kinds:
                    raise ValueError("Unknown SOI")
                latest[value] = kind
            elif kind in ("add_constraint", "remove_constraint"):
                stops[value] = kind
            elif kind != "actual_unload":
                raise ValueError("Unknown event")
        open_jobs = [k for k, action in latest.items() if action == "open_job"]
        if open_jobs and goal is not None and goal <= day:
            eligible += 1
            total += len(open_jobs)
            rework += sum(kinds[k] for k in open_jobs)
            if "add_constraint" in stops.values():
                held += len(open_jobs)
    return (cut, names), dict(
        source=digest(manifest),
        eligible=eligible,
        open=total,
        baseline=total - rework,
        rework=rework,
        held=held,
        changed=changed,
        reusable=safe,
    )


def reconcile(report, home):
    state = (None, {})
    summary = []
    for scene in SCENES:
        prior, _ = state
        state, raw = census(home / "source", scene, state)
        if prior is not None and state[0] - prior != report.get("shift_minutes", 720):
            raise ValueError("Unexpected interval")
        group = [r for r in report["rows"] if r["scene"] == scene]
        if sorted(r["mode"] for r in group) != ["delta", "full", "reuse"]:
            raise ValueError("Missing matched path")
        cold = scene in ("initial", "recovery")
        for row in group:
            if (
                any(
                    row[k] != raw[k]
                    for k in ("source", "eligible", "open", "baseline", "rework")
                )
                or row["blocked"].get("hold", 0) != raw["held"]
            ):
                raise ValueError(f"{scene} source census mismatch")
            fallback = scene == "fallback" and row["mode"] != "full"
            reset = cold or fallback or row["mode"] == "full"
            pulled = 30 if reset else raw["changed"]
            reused = raw["reusable"] if row["mode"] == "reuse" and not reset else 0
            if (
                row["fallback"] is not fallback
                or row["fetched"] != pulled
                or row["reused"] != reused
            ):
                raise ValueError(f"{scene} pull or reuse mismatch")
        reuse = next(r for r in group if r["mode"] == "reuse")
        summary.append(
            dict(
                scene=scene,
                **raw,
                fetched=reuse["fetched"],
                reused=reuse["reused"],
                fallback=reuse["fallback"],
            )
        )
    if len(report["rows"]) != 3 * len(summary):
        raise ValueError("Unexpected path")
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("home", type=Path)
    args = cli.parse_args()
    report = json.loads((args.home / "report.json").read_bytes())
    print(json.dumps(reconcile(report, args.home), indent=2))
