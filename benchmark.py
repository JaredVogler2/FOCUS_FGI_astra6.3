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
from shift_calendar import credit
from verify import verify, verify_board
from workload import SCENES, Calendar, capture, digest, encode, protected

MODES = ("full", "delta", "reuse")


def stamp(t):
    return datetime.fromtimestamp(t * 60, timezone.utc).strftime("%Y-%m-%d %H:%M")


def lead(c, p):
    starts = {s.start for s in c.slots if s.shift == c.slots[0].shift}
    return sorted(
        (b for b in p.work if b.start in starts and c.is_operation(b.key)),
        key=lambda b: (b.start, b.key),
    )


def board(c, p, calendar=Calendar.CONTROL):
    if c.inspections or p.inspection_revision:
        verify(c, p)
    work = lead(c, p)
    if c.inspections:
        starts = {s.start for s in c.slots if s.shift == c.slots[0].shift}
        work.extend(
            b for b in p.work if b.start in starts and not c.is_operation(b.key)
        )
        work.sort(key=lambda b: (b.start, b.key))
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
    if calendar is Calendar.THREE_SHIFT:
        credited = credit(datetime.fromtimestamp(c.cutoff * 60, timezone.utc), c.zone)
        lines.insert(
            1, '<meta name="viewport" content="width=device-width, initial-scale=1">'
        )
        lines.insert(
            4,
            "<style>body{margin:1rem}tr{break-inside:avoid} @media screen and (max-width:780px){body{margin:.5rem}thead{position:static;display:none}table,tbody,tr,td{display:block}tr{border:1px solid #bcc;margin:.7rem 0}td{overflow-wrap:anywhere}td:before{content:attr(data-label);display:inline-block;width:39%;font-weight:600}td:empty{display:none}}</style>",
        )
        lines[-3] = (
            f"<p>{stamp(c.cutoff)} – {stamp(c.cutoff + calendar.value)} UTC · {len(work)} assignments"
            f" · {len(p.blocked)} unplaced in horizon</p>"
        )
        lines.insert(
            -1,
            f"<p>Credited {credited['credit_date']} · Shift {credited['shift_number']}</p>",
        )
    tag_lines = {}
    if c.inspections:
        for state in c.inspections.balances.values():
            tag_lines.update((t.key, state.spec.link.line_number) for t in state.tags)
        blocked = sum(c.is_operation(k) for k in p.blocked)
        count = len(c.inspections.estimates)
        lines = [
            line.replace(
                f"{len(p.blocked)} unplaced in horizon",
                f"{blocked} real SOIs unplaced in horizon · {count} estimates in forecast only",
            )
            for line in lines
        ]
    labels = (
        "Start UTC",
        "End UTC",
        "Aircraft",
        "SOI",
        "Type",
        "Crew (role)",
        "Tool",
        "Parts",
        "Protected",
    )
    for b in work:
        j = c.jobs[b.key]
        key = b.key
        kind = "Rework" if j.rework else "Baseline"
        if c.inspections and key in c.inspections.activities:
            action = c.inspections.activities[key]
            link = c.inspections.balances[action.baseline].spec.link
            key = f"{link.soi} · Line {link.line_number}"
            kind = {"opening": "Open inspection", "revalidation": "Revalidate"}[
                action.phase
            ]
        elif c.inspections and key in c.inspections.balances:
            link = c.inspections.balances[key].spec.link
            key = f"{link.soi} · Line {link.line_number}"
            kind = "Close baseline"
        elif key in tag_lines:
            key += f" · Line {tag_lines[key]}"
            kind = "CI rework"
        values = [
            stamp(b.start),
            stamp(b.start + j.minutes),
            j.aircraft,
            key,
            kind,
            ", ".join(f"{n} ({role})" for n, role in zip(b.crew, j.roles)),
            j.tool or "—",
            ", ".join(j.parts) or "—",
            "Yes" if b in c.locks else "",
        ]
        cells = "".join(
            (
                f'<td data-label="{label}">'
                if calendar is Calendar.THREE_SHIFT
                else "<td>"
            )
            + escape(value)
            + "</td>"
            for label, value in zip(labels, values, strict=True)
        )
        lines.append("<tr>" + cells + "</tr>")
    lines.append("</tbody></table></html>")
    return "\n".join(lines).encode()


def serialize(p):
    return encode(
        dict(
            work=[[b.key, b.start, b.crew] for b in p.work],
            blocked=p.blocked,
            finish=p.finish,
            penalties=p.penalties,
            **(
                {"inspection_revision": p.inspection_revision}
                if p.inspection_revision is not None
                else {}
            ),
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


def capture_reference(c, plan, span, source_hash, labor_hash=None):
    """Freeze the source confirmations visible on this cut, including CI work.

    The simulator publishes ordinary completions at snapshot boundaries. A
    CI event also carries its own physical and recording times.
    """
    from shift_cycle import Completion, freeze

    posted = {}
    if c.inspections:
        for k, balance in c.inspections.balances.items():
            if balance.closed is not None:
                posted[k] = balance.closed_recorded
            for tag in balance.tags:
                if tag.state == "resolved":
                    posted[tag.key] = tag.recorded
    confirmations = [
        Completion(
            k, c.jobs[k].aircraft if k in c.jobs else None, end, posted.get(k, c.cutoff)
        )
        for k, (_, end) in c.completed.items()
        if c.cutoff - span < end <= c.cutoff
    ]
    return freeze(
        c, plan, c.cutoff + span, confirmations, materials=source_hash, labor=labor_hash
    )


def cycle(
    root,
    out,
    store,
    mode,
    scene,
    prior,
    pins=(),
    cut_clock=None,
    *,
    labor_hash=None,
    probe=None,
    inspection_input=None,
):
    start = perf_counter()
    if cut_clock is not None:
        start = min(cut_clock, start)
    calendar = store.calendar
    fallback = False
    try:
        c, fetched, reused = store.pull(root, scene, mode, pins)
    except InvalidCache:
        fallback = True
        c, fetched, reused = store.pull(root, scene, "full", pins)
    history = None
    if labor_hash is not None:
        c, history = load_labor(root, c, labor_hash)
    if inspection_input is not None:
        c = inspection_input(root, c)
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
    html = board(c, detached, calendar)
    page = out / "lead.html"
    pending = out / "lead.pending"
    pending.write_bytes(html)
    rendered = pending.read_bytes()
    expected = verify_board(
        c, p, rendered, three_shift=calendar is Calendar.THREE_SHIFT
    )
    duties = 0
    if c.inspections:
        frozen = capture_reference(
            c, p, calendar.value, digest((root / scene).read_bytes()), labor_hash
        )
        duties = len(frozen.appointments)
        if len(frozen.assignments) != len(lead(c, p)):
            raise ValueError("CI dispatch count differs from frozen plan")
    if (
        rendered != board(c, p, calendar)
        or html.count(b"<tr>") != len(lead(c, p)) + duties + 1
    ):
        raise ValueError("board readback")
    pending.replace(page)
    file_ready = perf_counter() - start
    if probe is not None:
        # The browser adapter must independently recover every visible row on both displays.
        desktop = probe(page, "desktop")
        if desktop != expected:
            raise ValueError("desktop display incomplete")
        desktop_ready = perf_counter() - start
        phone = probe(page, "phone")
        if phone != expected:
            raise ValueError("phone display incomplete")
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
    placed, blocked = p.work, p.blocked
    if c.inspections:
        jobs = {k: j for k, j in jobs.items() if c.is_operation(k)}
        placed = [b for b in p.work if c.is_operation(b.key)]
        blocked = {k: v for k, v in p.blocked.items() if c.is_operation(k)}
    prior_duties = None
    if c.inspections and prior is not None:
        prior, prior_duties = prior
    daily = Counter((b.start - c.cutoff) // 1440 for b in placed)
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
        planned=len(placed),
        blocked=dict(Counter(blocked.values())),
        covered=sum(v is not None for v in p.finish.values()),
        penalty=p.total,
        known_subtotal=sum(x for x in p.penalties.values() if x is not None),
        next_shift=len(current),
        protected=sum(b in c.locks for b in current),
        churn=changes(prior, current) if prior is not None else None,
        peak_day=max(daily.values(), default=0),
        days=max(daily, default=-1) + 1,
    )
    if c.inspections:
        graph = c.inspections
        appointments = [
            b for b in p.work if b.key in graph.activities and b.start < frozen.until
        ]
        record["inspections"] = dict(
            revision=graph.revision,
            plan_id=frozen.id,
            families=len(graph.balances),
            forecast_only=len(graph.estimates),
            placed_estimates=sum(b.key in graph.estimates for b in p.work),
            blocked_estimates=sum(k in graph.estimates for k in p.blocked),
            appointments=duties,
            duty_churn=changes(prior_duties, appointments)
            if prior_duties is not None
            else None,
            actual_minutes=sum(s.actual_minutes for s in graph.balances.values()),
            released=sum(
                max(0, s.spec.expected - len(s.tags) - s.remaining)
                for s in graph.balances.values()
            ),
            issued=sum(len(s.tags) for s in graph.balances.values()),
            open_actual=sum(len(s.outstanding) for s in graph.balances.values()),
            closed_writeups=sum(s.writeup is not None for s in graph.balances.values()),
            reserve_minutes=sum(s.estimated_minutes for s in graph.balances.values()),
        )
    if probe is not None:
        record.update(
            file_s=round(file_ready, 4),
            desktop_s=round(desktop_ready, 4),
            rendered=dict(
                verified_rows=len(expected),
                cells=digest(encode(expected)),
                desktop=1440,
                phone=390,
            ),
        )
    if history is not None:
        record["experience"] = evidence(history, p, labor_hash)
    span = calendar.value
    if calendar is Calendar.THREE_SHIFT:
        opening = datetime.fromtimestamp(c.cutoff * 60, timezone.utc)
        # In this UTC workload a reporting day starts at 22:00 of the prior day.
        credited_days = Counter((b.start + 120) // 1440 for b in placed)
        record["shift"] = dict(
            **credit(opening, c.zone),
            opening=opening.isoformat(timespec="minutes"),
            minutes=span,
            peak_credited_day=max(credited_days.values(), default=0),
        )
    next_work = [b for b in placed if c.cutoff + span <= b.start < c.cutoff + 2 * span]
    if c.inspections:
        next_work = (
            next_work,
            [
                b
                for b in p.work
                if b.key in graph.activities
                and b.key not in graph.estimates
                and c.cutoff + span <= b.start < c.cutoff + 2 * span
            ],
        )
    return record, next_work


def run(
    size=50000,
    directory="results",
    *,
    experience=False,
    calendar=Calendar.CONTROL,
    probe=None,
    order_offset=0,
):
    if type(order_offset) is not int or order_offset not in range(len(MODES)):
        raise ValueError("Invalid refresh order offset")
    home = Path(directory)
    root = home / "source"
    capture(root, size, calendar)
    labor_hash = capture_labor(root, size, calendar) if experience else None
    stores = {m: Store(calendar) for m in MODES}
    prior = None
    report = {"python": platform.python_version(), "size": size, "rows": []}
    if order_offset:
        report["order_offset"] = order_offset
    if probe is not None:
        report["display_check"] = "chromium-desktop-and-phone"
    if calendar is Calendar.THREE_SHIFT:
        report["shift_minutes"] = calendar.value
    for i, scene in enumerate(SCENES):
        # Exact reservations are input facts, independent of candidate selection.
        pins = [b for j in range(i, len(SCENES)) for b in protected(size, j, calendar)]
        if scene == "recovery":
            stores = {m: Store(calendar) for m in MODES}
        if scene == "fallback":
            for m in ("delta", "reuse"):
                store = stores[m]
                entry = store.entries["A28"]
                store.entries["A28"] = replace(
                    entry, row=replace(entry.row, open_jobs=())
                )
        reference = None
        first = (i + order_offset) % len(MODES)
        for mode in MODES[first:] + MODES[:first]:
            row, next_work = cycle(
                root,
                home / scene / mode,
                stores[mode],
                mode,
                scene,
                prior,
                pins,
                labor_hash=labor_hash,
                probe=probe,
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
            if probe is not None:
                key = (*key, row["rendered"])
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
    parser.add_argument(
        "--three-shift",
        action="store_true",
        help="Run consecutive 14:00, 22:00, 06:00 UTC openings with distinct shift rosters",
    )
    args = parser.parse_args()
    run(
        args.jobs,
        args.out,
        experience=args.experience,
        calendar=Calendar.THREE_SHIFT if args.three_shift else Calendar.CONTROL,
    )
