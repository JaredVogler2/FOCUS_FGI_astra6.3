"""Extra synthetic CI stress test. Original control receipts remain unchanged."""

import argparse
from dataclasses import replace
import json
from datetime import datetime, timedelta, timezone
from math import isfinite
from time import perf_counter
from pathlib import Path

from benchmark import capture_reference, cycle, lead, restore
from experience_benchmark import capture_labor, load_labor
from inspection_events import Fact, Inspection, Link
from inspections import prepare
from model import Job
from refresh import Store
from verify import verify, verify_board
from workload import Calendar, SCENES, capture, digest, encode, protected

CAL = Calendar.THREE_SHIFT
MODES = ("full", "delta", "reuse")
SIZE = 50000


def write_feed(root):
    # Nine independent baseline roots per aircraft. No mapping to an operational identity.
    links, events = [], []
    for i in range(30):
        a = f"A{i:02}"
        for n in range(9):
            # The busy cut completes ordinary roots through 710 on the pinned aircraft.
            # Select a disjoint set so none can close without a CI acceptance record.
            key = f"{a}-{800 + 10 * n:04}"
            links.append([a, f"{9000 + i}", f"CHECK-{n + 1:02}", key, 30])
        if not 3 <= i <= 28:
            continue
        base = links[-9][3]

        def add(step, kind, tag=None):
            events.append([base, kind, CAL.cutoff(step) - 30, len(events), tag])

        add(1, "started")
        for j in range(12):
            add(2, "issued", f"{a}-CI-{j + 1:03}")
            add(3 if j < 5 else 5, "resolved", f"{a}-CI-{j + 1:03}")
        add(4, "writeup_complete")
        add(6, "validation_passed")
    packet = encode([links, events])
    (root / "inspection.json").write_bytes(packet)
    return digest(packet)


def attach(root, c, checksum):
    raw = (root / "inspection.json").read_bytes()
    if digest(raw) != checksum:
        raise ValueError("Corrupt CI source")
    bindings, events = json.loads(raw)
    policies = {}
    for a, line, soi, key, count in bindings:
        appointment = Job(a, 45, ("qa",), team="qa", requirements=(("inspect",),))
        placeholder = Job(a, 60, rework=True, team="work", requirements=(("fit",),))
        if key in policies:
            raise ValueError("Duplicated CI mapping")
        policies[key] = Inspection(
            Link(a, line, soi), key, count, appointment, placeholder, appointment
        )
    ledger = []
    for key, kind, at, seq, tag in events:
        policy = policies[key]
        work = replace(policy.estimate, minutes=90) if kind == "issued" else None
        ledger.append(Fact(f"fact-{seq}", policy.link, kind, at, at, seq, tag, work))
    return prepare(c, policies.values(), ledger)


def pins(i):
    return [p for j in range(i, len(SCENES)) for p in protected(SIZE, j, CAL)]


def require(ok, what):
    if not ok:
        raise ValueError(what)


def audit(report, home=None):
    """Validate the actual SOI and separate conditional census for every measured path."""
    rows = report["rows"]
    require(len(rows) == 21 and report["size"] == SIZE, "Missing inspection path")
    require(
        report["display_check"] == "chromium-desktop-and-phone"
        and report["shift_minutes"] == 480
        and report["scenario"] == "inspection-reserve",
        "Wrong inspection display contract",
    )

    def hash_ok(value):
        return (
            isinstance(value, str)
            and len(value) == 64
            and all(c in "0123456789abcdef" for c in value)
        )

    require(
        hash_ok(report["inspections"]) and hash_ok(report["labor"]),
        "Missing inspection source",
    )
    selected_ids = set()
    first = datetime(2031, 1, 1, 14, tzinfo=timezone.utc)
    ignore = {
        "mode",
        "fetched",
        "reused",
        "pull_s",
        "file_s",
        "desktop_s",
        "board_s",
        "forecast_s",
        "fallback",
    }
    for i, scene in enumerate(SCENES):
        group = rows[3 * i : 3 * i + 3]
        common = None
        if home:
            source = home / "source"
            c, _, _ = Store(CAL).pull(source, scene, "full", pins(i))
            c, _ = load_labor(source, c, report["labor"])
            c = attach(source, c, report["inspections"])
        for j, r in enumerate(group):
            require(
                (r["scene"], r["mode"]) == (scene, MODES[(i + j) % 3]),
                "Unmatched CI case",
            )
            normalized = {k: v for k, v in r.items() if k not in ignore}
            if common is not None:
                require(common == normalized, "Divergent CI decisions")
            common = normalized
            control = r["inspections"]
            require(
                all(
                    hash_ok(x)
                    for x in (
                        r["source"],
                        r["board"],
                        r["forecast"],
                        r["decisions"],
                        control["plan_id"],
                        control["revision"],
                        r["rendered"]["cells"],
                    )
                ),
                "Invalid evidence key",
            )
            if not j:
                require(
                    control["plan_id"] not in selected_ids, "Repeated inspection plan"
                )
                selected_ids.add(control["plan_id"])
            t = first + timedelta(hours=8 * i)
            credited = t.date() + timedelta(days=int(t.hour == 22))
            s = r["shift"]
            require(
                s["opening"] == t.isoformat(timespec="minutes")
                and s["credit_date"] == credited.isoformat()
                and s["minutes"] == 480
                and s["shift_number"] == {6: 1, 14: 2, 22: 3}[t.hour]
                and r["next_shift"] <= s["peak_credited_day"] <= r["planned"],
                "Wrong inspection calendar",
            )
            h = r["experience"]
            require(
                h["labor"] == report["labor"]
                and h["transactions"] > 0
                and h["threshold"] == 90
                and h["unchanged_schedule"] is True
                and h["critical"] + h["development"]
                == h["changed"]
                <= r["next_shift"] - r["protected"],
                "Staffing evidence",
            )
            for x, n in [
                (r["churn"], r["next_shift"]),
                (control["duty_churn"], control["appointments"]),
            ]:
                require(
                    (not i and x is None)
                    or (
                        i
                        and isinstance(x, dict)
                        and set(x) == {"kept", "changed", "added", "removed"}
                        and all(type(a) is int and a >= 0 for a in x.values())
                        and x["kept"] + x["changed"] + x["added"] == n
                    ),
                    "Missing commitment delta",
                )
            issued = 0 if i < 2 else 312
            active = (0, 0, 312, 182, 182, 0, 0)[i]
            reserve = (8100, 8100, 7788, 7788, 7320, 7320, 7320)[i]
            base = (50000, 49992, 49520, 49512, 49504, 49496, 49488)[i]
            require(
                control["families"] == 270
                and control["issued"] == issued
                and control["open_actual"] == active
                and control["forecast_only"] == reserve
                and control["closed_writeups"] == (26 if i >= 4 else 0)
                and control["placed_estimates"] + control["blocked_estimates"]
                == reserve
                and control["reserve_minutes"] == 60 * reserve
                and control["released"] == (468 if i >= 4 else 0)
                and control["actual_minutes"] == 90 * active
                and control["blocked_estimates"] == (0, 270, 270, 540, 0, 240, 240)[i]
                and control["forecast_only"] + issued + control["released"] == 8100
                and r["open"]
                == base + active
                == r["baseline"] + r["rework"]
                == r["planned"] + sum(r["blocked"].values())
                and r["rework"] == 20000 + active,
                "Fictitious, missing or duplicated CI demand",
            )
            require(
                r["eligible"] == 30
                and r["covered"] == (30, 29, 29, 28, 30, 29, 29)[i]
                and sum(r["blocked"].values())
                == (0, 1666, 1666, 3317, 0, 1651, 1651)[i]
                and set(r["blocked"]).issubset({"hold"})
                and r["verified"] is True
                and r["protected"] == 8
                and (not i or r["churn"]["kept"] >= 8),
                "Unverified or moved commitment",
            )
            require(
                (r["penalty"] is None) == (r["covered"] < 30),
                "Unknown inspection release priced",
            )
            if r["covered"] == 30:
                require(
                    r["penalty"] == r["known_subtotal"] <= r["count_first_penalty"],
                    "CI objective regression",
                )
            require(
                r["fallback"] == (scene == "fallback" and r["mode"] != "full"),
                "Fallback",
            )
            if r["mode"] == "full" or scene in ("initial", "fallback", "recovery"):
                require(
                    r["fetched"] == 30 and not r["reused"],
                    "Incomplete inspection rebuild",
                )
            if scene in ("quiet", "late") and r["mode"] == "reuse":
                require(r["reused"] > 0, "Missing reuse")
            evidence = r["rendered"]
            require(
                evidence["desktop"] == 1440
                and evidence["phone"] == 390
                and evidence["verified_rows"]
                == r["next_shift"] + control["appointments"]
                and r["next_shift"] >= 8
                and len(evidence["cells"]) == 64,
                "Incomplete CI display",
            )
            require(
                all(
                    type(r[k]) in (int, float) and isfinite(r[k])
                    for k in ("pull_s", "file_s", "desktop_s", "board_s", "forecast_s")
                )
                and 0
                < r["pull_s"]
                <= r["file_s"]
                <= r["desktop_s"]
                <= r["board_s"]
                <= r["forecast_s"]
                and isfinite(r["forecast_s"]),
                "CI timing",
            )
            ordinary = scene not in ("initial", "recovery")
            require(
                r["ordinary"] is ordinary
                and (
                    (not ordinary and r["within_900s"] is None)
                    or (ordinary and r["board_s"] <= 900 and r["within_900s"] is True)
                ),
                "Late CI board",
            )
            if home:
                out = home / scene / r["mode"]
                doc = (out / "lead.html").read_bytes()
                forecast = (out / "forecast.json").read_bytes()
                require(
                    digest(doc) == r["board"]
                    and digest(forecast) == r["forecast"]
                    and digest((source / scene).read_bytes()) == r["source"],
                    "Changed CI output",
                )
                plan = restore(forecast)
                verify(c, plan)
                cells = verify_board(c, plan, doc, three_shift=True)
                baseline = capture_reference(c, plan, 480, r["source"], report["labor"])
                require(
                    baseline.id == control["plan_id"]
                    and baseline.inspection_revision == control["revision"]
                    and len(baseline.appointments) == control["appointments"]
                    and len(baseline.assignments)
                    == len(lead(c, plan))
                    == r["next_shift"]
                    and len(baseline.source.open_work) == r["open"]
                    and plan.total == r["penalty"]
                    and sum(p for p in plan.penalties.values() if p is not None)
                    == r["known_subtotal"]
                    and sum(c.is_operation(b.key) for b in plan.work) == r["planned"],
                    "CI source, plan or workload mismatch",
                )
                require(
                    digest(encode(cells)) == evidence["cells"]
                    and len(cells) == evidence["verified_rows"],
                    "CI cells",
                )
    return max(r["board_s"] for r in rows if r["ordinary"])


def run(home):
    from check_readiness import browser_probe

    if home.exists():
        raise ValueError("Choose a fresh inspection output directory")
    root = home / "source"
    capture(root, SIZE, CAL)
    labor = capture_labor(root, SIZE, CAL)
    packet = write_feed(root)
    report = dict(
        scenario="inspection-reserve",
        shift_minutes=CAL.value,
        display_check="chromium-desktop-and-phone",
        size=SIZE,
        labor=labor,
        inspections=packet,
        rows=[],
    )
    prior = None
    with browser_probe() as probe:
        for i, scene in enumerate(SCENES):
            if scene in ("initial", "recovery"):
                stores = {m: Store(CAL) for m in MODES}
            if scene == "fallback":
                for m in ("delta", "reuse"):
                    entry = stores[m].entries["A28"]
                    stores[m].entries["A28"] = replace(
                        entry, row=replace(entry.row, open_jobs=())
                    )
            for j in range(3):
                mode = MODES[(i + j) % 3]
                cutoff_clock = perf_counter()
                row, next_work = cycle(
                    root,
                    home / scene / mode,
                    stores[mode],
                    mode,
                    scene,
                    prior,
                    pins(i),
                    cut_clock=cutoff_clock,
                    labor_hash=labor,
                    probe=probe,
                    inspection_input=lambda path, c: attach(path, c, packet),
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
                    row["inspections"]["forecast_only"],
                    flush=True,
                )
            prior = next_work
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--out", type=Path)
    source.add_argument("--audit", type=Path)
    cli.add_argument("--files", action="store_true")
    args = cli.parse_args()
    report = run(args.out) if args.out else json.loads(args.audit.read_bytes())
    home = (args.out or args.audit.parent) if args.files else None
    print(f"Worst ordinary verified CI display {audit(report, home):.4f} s")
