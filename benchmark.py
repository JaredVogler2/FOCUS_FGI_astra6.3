"""Measure from simulated cutoff/first local pull through verified readback."""

import argparse
import json
import platform
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from time import perf_counter

from experience_benchmark import capture_labor, evidence, load_labor
from model import Booking, Plan, eligible
from planner import solve
from refresh import InvalidCache, Store
from verify import verify, verify_board
from workload import SCENES, capture, digest, encode, protected

MODES = ("full", "delta", "reuse")


def stamp(t):
    return datetime.fromtimestamp(t * 60, timezone.utc).strftime("%Y-%m-%d %H:%M")


def lead(c, p):
    starts = {s.start for s in c.slots if s.shift == c.slots[0].shift}
    return sorted(
        (b for b in p.work if b.start in starts), key=lambda b: (b.start, b.key)
    )


def board(c, p):
    work = lead(c, p)
    missing = ", ".join(
        escape(r.aircraft) for r in c.rows if r.status == "unknown_date"
    )
    last = max(
        (s.end for s in c.slots if s.shift == c.slots[0].shift), default=c.cutoff
    )
    lines = [
        '<!doctype html><html lang="en"><meta charset="utf-8">',
        "<title>FGI | Synthetic lead board</title>",
        "<style>body{font:16px system-ui;margin:2rem;color:#173244}table{width:100%;"
        "border-collapse:collapse}th,td{padding:.55rem;text-align:left;border-bottom:1px solid #bcc}"
        "thead{position:sticky;top:0;background:#173244;color:white}tr:nth-child(even){background:#eff6f6}"
        "@media print{thead{position:static}}</style>",
        "<h1>FGI · Synthetic lead board</h1><b>Research only · No dispatch authority</b>",
        f"<p>{stamp(c.cutoff)} – {stamp(last)} UTC · {len(work)} assignments"
        f" · {len(p.blocked)} unplaced in horizon</p>",
        f"<p>Missing goals · {missing or 'None'}</p>",
        "<table><thead><tr><th>UTC start<th>End<th>Aircraft<th>Operation<th>Type"
        "<th>Crew (role)<th>Tool<th>Parts<th>Protected</tr></thead><tbody>",
    ]
    for b in work:
        j = c.jobs[b.key]
        values = [
            stamp(b.start),
            stamp(b.start + j.minutes),
            j.aircraft,
            b.key,
            "Rework" if j.rework else "Baseline",
            ", ".join(f"{n} ({role})" for n, role in zip(b.crew, j.roles)),
            j.tool or "—",
            ", ".join(j.parts) or "—",
            "Yes" if b in c.locks else "",
        ]
        lines.append(
            "<tr>" + "".join("<td>" + escape(x) + "</td>" for x in values) + "</tr>"
        )
    lines.append("</tbody></table></html>")
    return "\n".join(lines).encode()


def serialize(p):
    return encode(
        dict(
            work=[[b.key, b.start, b.crew] for b in p.work],
            blocked=p.blocked,
            finish=p.finish,
            penalties=p.penalties,
        )
    )


def restore(data):
    obj = json.loads(data)
    obj["work"] = [Booking(k, t, tuple(names)) for k, t, names in obj["work"]]
    return Plan(**obj)


def changes(prior, current):
    old = {b.key: b for b in prior}
    new = {b.key: b for b in current}
    same = len(set(prior) & set(current))
    return dict(
        kept=same,
        changed=len(old.keys() & new.keys()) - same,
        removed=len(old.keys() - new.keys()),
        added=len(new.keys() - old.keys()),
    )


def cycle(
    root, out, store, mode, scene, prior, pins=(), cut_clock=None, *, labor_hash=None
):
    start = perf_counter()
    if cut_clock is not None:
        start = min(cut_clock, start)
    fallback = False
    try:
        c, fetched, reused = store.pull(root, scene, mode, pins)
    except InvalidCache:
        fallback = True
        c, fetched, reused = store.pull(root, scene, "full", pins)
    history = None
    if labor_hash is not None:
        c, history = load_labor(root, c, labor_hash)
    pull = perf_counter() - start
    trials = []

    def observe(order, candidate):
        trials.append(
            dict(
                order=order,
                total=candidate.total,
                unknown=sorted(a for a, v in candidate.penalties.items() if v is None),
                known_subtotal=sum(
                    v for v in candidate.penalties.values() if v is not None
                ),
            )
        )

    p = solve(c, observe=observe, experience=history)
    verify(c, p)
    out.mkdir(parents=True, exist_ok=True)
    data = serialize(p)
    detached = restore(data)
    verify(c, detached)
    html = board(c, detached)
    page = out / "lead.html"
    pending = out / "lead.pending"
    pending.write_bytes(html)
    rendered = pending.read_bytes()
    verify_board(c, p, rendered)
    if rendered != board(c, p) or html.count(b"<tr>") != len(lead(c, p)) + 1:
        raise ValueError("board readback")
    pending.replace(page)
    ready = perf_counter() - start
    forecast = out / "forecast.json"
    pending = out / "forecast.pending"
    pending.write_bytes(data)
    readback = pending.read_bytes()
    if readback != data:
        raise ValueError("forecast readback")
    verify(c, restore(readback))
    pending.replace(forecast)
    finished = perf_counter() - start
    current = lead(c, p)
    jobs = eligible(c)
    daily = Counter((b.start - c.cutoff) // 1440 for b in p.work)
    rework = sum(j.rework for j in jobs.values())
    ordinary = scene not in ("initial", "recovery")
    record = dict(
        scene=scene,
        mode=mode,
        ordinary=ordinary,
        fallback=fallback,
        fetched=fetched,
        reused=reused,
        source=digest((root / scene).read_bytes()),
        pull_s=round(pull, 4),
        board_s=round(ready, 4),
        forecast_s=round(finished, 4),
        within_900s=ready <= 900 if ordinary else None,
        board=digest(html),
        forecast=digest(data),
        verified=True,
        candidates=len(trials),
        count_first_penalty=trials[0]["total"],
        decisions=digest(encode(trials)),
        eligible=len(p.finish),
        open=len(jobs),
        baseline=len(jobs) - rework,
        rework=rework,
        planned=len(p.work),
        blocked=dict(Counter(p.blocked.values())),
        covered=sum(v is not None for v in p.finish.values()),
        penalty=p.total,
        known_subtotal=sum(x for x in p.penalties.values() if x is not None),
        next_shift=len(current),
        protected=sum(b in c.locks for b in current),
        churn=changes(prior, current) if prior is not None else None,
        peak_day=max(daily.values(), default=0),
        days=max(daily, default=-1) + 1,
    )
    if history is not None:
        record["experience"] = evidence(history, p, labor_hash)
    next_work = [b for b in p.work if c.cutoff + 720 <= b.start < c.cutoff + 1440]
    return record, next_work


def run(size=50000, directory="results", *, experience=False):
    home = Path(directory)
    root = home / "source"
    capture(root, size)
    labor_hash = capture_labor(root, size) if experience else None
    stores = {m: Store() for m in MODES}
    prior = None
    report = {"python": platform.python_version(), "size": size, "rows": []}
    for i, scene in enumerate(SCENES):
        # Exact reservations are input facts, independent of candidate selection.
        pins = [b for j in range(i, len(SCENES)) for b in protected(size, j)]
        if scene == "recovery":
            stores = {m: Store() for m in MODES}
        if scene == "fallback":
            for m in ("delta", "reuse"):
                store = stores[m]
                entry = store.entries["A28"]
                store.entries["A28"] = replace(
                    entry, row=replace(entry.row, open_jobs=())
                )
        reference = None
        for mode in MODES[i % 3 :] + MODES[: i % 3]:
            row, next_work = cycle(
                root,
                home / scene / mode,
                stores[mode],
                mode,
                scene,
                prior,
                pins,
                labor_hash=labor_hash,
            )
            report["rows"].append(row)
            (home / "report.json").write_text(json.dumps(report, indent=2) + "\n")
            print(
                scene,
                mode,
                row["board_s"],
                row["forecast_s"],
                row["covered"],
                row["penalty"],
                row["reused"],
                flush=True,
            )
            key = (row["source"], row["board"], row["forecast"], row["decisions"])
            if experience:
                key = (*key, row["experience"])
            if reference is not None and key != reference:
                raise ValueError("mode divergence")
            reference = key
            if row["fallback"] != (scene == "fallback" and mode != "full"):
                raise ValueError("wrong fallback path")
            if row["planned"] + sum(row["blocked"].values()) != row["open"]:
                raise ValueError("census drift")
            if size == 50000:
                if scene == "initial" and (row["baseline"], row["rework"]) != (
                    30000,
                    20000,
                ):
                    raise ValueError("reference mix")
                if row["protected"] != 8 or (prior and row["churn"]["kept"] < 8):
                    raise ValueError("lost protected work")
                if (
                    row["covered"]
                    != dict(
                        initial=30,
                        quiet=29,
                        busy=29,
                        late=28,
                        removal=30,
                        fallback=29,
                        recovery=29,
                    )[scene]
                ):
                    raise ValueError("unexpected coverage")
        prior = next_work
    if any(r["within_900s"] is False for r in report["rows"]):
        raise TimeoutError("ordinary board exceeded 900 seconds")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=int, default=50000)
    parser.add_argument("--out", default="results")
    parser.add_argument(
        "--experience",
        action="store_true",
        help="Include clock history, credential checks and schedule-preserving crew preference",
    )
    args = parser.parse_args()
    run(args.jobs, args.out, experience=args.experience)
