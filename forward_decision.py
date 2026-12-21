"""Same fleet economics and upgrade gates applied to the ECD experiment."""

import argparse
import json
from pathlib import Path

from audit_fleet import METHODS, MODES, check
from fleet_decision import rank_verified
from fleet_evaluation import counts, distribution, path, tradeoffs
from fleet_source import SUITES
from forward_audit import audit, equivalent
from workload import digest, encode


ROOT = Path(__file__).parent / "evidence" / "forward"
FIELDS = (
    "size",
    "implementation",
    "policy",
    "budget",
    "preference",
    "display",
    "zone",
    "runtime",
    "git",
)


def decision(docs):
    check(
        [d["suite"] for d in docs] == list(SUITES),
        "Incomplete study or wrong run order",
    )
    groups = {}
    sources = set()
    for doc in docs:
        check(
            doc["matrix"] == "methods"
            and doc["size"] == 50000
            and all(docs[0][k] == doc[k] for k in FIELDS)
            and doc["source"]["physical"] not in sources,
            "Unmatched study methods",
        )
        groups[doc["suite"]] = audit(doc)
        sources.add(doc["source"]["physical"])
    return rank_verified(docs, groups)


def report(docs, refresh):
    verdict = decision(docs)
    selected = verdict["selected"]
    held = next(doc for doc in docs if doc["suite"] == "heldout")
    check(
        refresh["matrix"] == "refresh"
        and refresh["refresh_method"] == selected
        and all(refresh[k] == held[k] for k in (*FIELDS, "source", "suite")),
        "Unmatched refresh experiment",
    )
    audit(refresh)
    master = {r["scene"]: r for r in held["rows"] if r["method"] == selected}
    for r in refresh["rows"]:
        equivalent(master[r["scene"]], r)

    views = {}
    for doc in docs:
        scenes = views[doc["suite"]] = {}
        for scene in doc["scenes"]:
            group = {r["method"]: r for r in doc["rows"] if r["scene"] == scene}
            row = group[selected]
            report = row["availability"]
            scenes[scene] = tradeoffs(group, selected) | dict(
                baseline=group["baseline"]["penalty"],
                selected=row["penalty"],
                baseline_priced=group["baseline"]["subtotal"],
                selected_priced=row["subtotal"],
                open=row["inputs"]["open"],
                placed=row["placed"],
                conditional=report["conditional_sois"],
                conditional_activities=report["conditional_activities"],
                standby=len(report["standby"]),
                capped=sum(p["capped"] for p in report["parts"]),
                overdue=sum(p["overdue"] for p in report["parts"]),
                board_s=row["board_s"],
                forecast_s=row["forecast_s"],
                status=row["status"],
            )
    cuts = [r for cases in views.values() for r in cases.values()]
    rows = [r for d in docs for r in d["rows"]]
    chosen = [r for r in rows if r["method"] == selected]
    all_rows = rows + refresh["rows"]
    total = path(all_rows)
    check(
        len(cuts) == 19
        and len(all_rows) == 135
        and total["cycles"] == 117
        and total["fallbacks"] == 8
        and sum(r["scene"] == "initial" for r in all_rows) == 9
        and sum(r["scene"] == "recovery" for r in all_rows) == 9,
        "Incomplete delivery set",
    )
    full = [r for r in cuts if r["selected"] is not None]
    check(len(full) == 12, "Missing priced cuts")
    savings = sum(r["baseline"] - r["selected"] for r in full)
    control = sum(r["baseline"] for r in full)
    modes = {
        m: path([r for r in refresh["rows"] if r["label_key"] == m]) for m in MODES
    }
    chosen_mode = min(modes, key=lambda m: modes[m]["board"]["median"])
    coverage = {
        k: sum(r[k] for r in cuts)
        for k in (
            "eligible",
            "finished",
            "priced",
            "open",
            "placed",
            "conditional",
            "conditional_activities",
            "assigned",
            "duties",
            "protected",
            "standby",
            "capped",
            "overdue",
        )
    }
    return verdict | dict(
        refresh_id=digest(encode(refresh)),
        timed_paths=len(all_rows),
        all_timing=total,
        chosen_timing=path(chosen),
        refresh=modes,
        refresh_choice=chosen_mode,
        coverage=coverage,
        views=views,
        mean_reduction_pct=round(100 * savings / control, 3),
        max_gap_pct=max(
            ((r["penalty"] - r["bound"]["covered"]) * 10000 + r["bound"]["covered"] - 1)
            // r["bound"]["covered"]
            for r in chosen
            if r["penalty"] is not None
        )
        / 100,
        daily=distribution(round(r["placed"] / r["days"], 1) for r in chosen),
        peak=distribution(r["peak_credited_day"] for r in chosen),
        witnesses=sum(r["training_witnesses"] for r in chosen),
        skipped=counts(r["crew"]["skipped"] for r in chosen),
        unmet=counts(r["crew"]["unmet"] for r in chosen),
        source_revision=docs[0]["git"],
        runtime=docs[0]["runtime"],
    )


def read(root=ROOT):
    def raw(s):
        return json.loads((root / (s + ".json")).read_bytes())

    docs = [raw(s) for s in SUITES]
    return docs, raw("refresh")


def summary(root=ROOT):
    docs, refresh = read(root)
    verdict = report(docs, refresh)
    check(
        verdict == json.loads((root / "decision.json").read_bytes()),
        "Forward selection differs from the audited replay",
    )
    return verdict, next(doc for doc in docs if doc["suite"] == "heldout")


def local(t):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return (
        datetime.fromisoformat(t)
        .astimezone(ZoneInfo("America/New_York"))
        .strftime("%b %d %H:%M")
    )


def markdown(result, held):
    winner = result["selected"]
    coverage = result["coverage"]
    selected = result["table"][winner]
    timings = result["all_timing"]
    full = selected["all_cases"]["full"]
    partial = selected["all_cases"]["partial"]

    def show(x):
        return "Unknown" if x is None else f"{x:,}"

    def fraction(d):
        return f"{d['satisfied']:,}/{d['opportunities']:,}"

    lines = [
        "# Forward scheduling with part ECDs",
        "",
        f"**{winner} · best verified plan found.** Synthetic replay of 19 cutoffs across seven workload families. Every one of the {coverage['eligible']} eligible aircraft observations had a forecast finish. All {coverage['placed']:,} open SOI observations have a booking. The same work can recur at successive cutoffs. These counts measure coverage, not throughput.",
        "",
        f"The selected method reduced mean modeled penalty by {result['mean_reduction_pct']:.2f}% across {full['cases']} fully priced cuts relative to baseline. The table compares methods on the same inputs, including identical hold estimates. Seven late cuts lack one tariff each. Those paired subtotals cannot establish a fleet saving. The broadest full gap to the resource lower bound is {result['max_gap_pct']:.2f}%. [Independent integer certificates](FORWARD_QUALITY.md) tighten these limits offline. Fleet optimality is unproved.",
        "",
        "## Why this method",
        "",
        "An upgrade requires a strictly cheaper fully priced case in development and in the two reserved workloads, no regressions on full totals or matched subtotals, verified hard rules and coverage, no timeout and a complete ordinary board within 900 seconds. Each method starts with the same incumbent and retains its checked improvements. A tie alone does not qualify.",
        "",
        "| Method | Compared to | Upgrade | Mean full cost | Full wins / ties / losses vs prior | Reserved full wins vs prior | Worst full increase | Worst partial increase | Board max s | Forecast max s |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for method in METHODS:
        cell = result["table"][method]
        challenge = cell.get("challenge")
        verdict = challenge or cell
        x = verdict["all_cases"]
        c = x["full"]
        upgrade = ("Yes" if challenge["upgrade"] else "No") if challenge else "Control"
        lines.append(
            f"| {method} | {verdict.get('incumbent', '—')} | {upgrade} | {cell['full_mean']:,.2f} | {c['wins']} / {c['ties']} / {c['losses']} | {verdict['held_out']['full']['wins']} | {c['worst_regression']:,} | {x['partial']['worst_regression']:,} | {cell['max_board_s']:.2f} | {cell['max_forecast_s']:.2f} |"
        )
    lines += [
        "",
        f"Versus baseline the selected plan won {full['wins']}/{full['cases']} full comparisons and {partial['wins']}/{partial['cases']} like-for-like partial comparisons. Worst increases were {full['worst_regression']:,} full and {partial['worst_regression']:,} partial. Methods run first on development. C and D are the reserved variants from the six-method study. This extension reuses their structures with additional dated inputs, independently of the original economic comparison.",
        "",
        "## Original estimate, date used and booked time",
        "",
        "Times below are Eastern on the 2031 heldout replay. The rolling cap is three calendar weeks at the same local time as the planning cutoff. A date without time starts at local midnight. The synthetic overdue policy provisionally uses the cutoff and flags the part until an actual arrival. A real arrival removes the date restriction. A forecast assumption cannot release an assignment onto the firm board.",
        "",
        "| Cut | SOI | Line | Part | Original ECD | Used for projection | Basis | SOI start | Successors |",
        "|---|---|---|---|---|---|---|---|---:|",
    ]
    for scene in ("busy", "late", "removal"):
        r = next(
            r for r in held["rows"] if r["method"] == winner and r["scene"] == scene
        )
        for p in r["availability"]["parts"]:
            basis = (
                "3-week cap"
                if p["capped"]
                else "Overdue"
                if p["overdue"]
                else "In hand " + local(p["actual_arrival"])
                if p["actual_arrival"]
                else "ECD"
            )
            original = local(p["ecd"]) if "T" in p["ecd"] else p["ecd"]
            used = local(p["used_at"]) if p["used_at"] else "—"
            lines.append(
                f"| {scene} | {p['soi']} | {p['line']} | {p['part']} | {original} | {used} | {basis} | {local(p['scheduled'])} | {p['successors']} |"
            )
    lines += [
        "",
        "Two additional inputs estimate the release of open review and late stop at Jan 3 06:00 and 14:00. They are synthetic forecasts, independent of parts and actual clearances. Without a dated release those holds stay unresolved. Estimates do not change a 744 penalty anchor, count as work performed or lift any certification, calendar, tool or inspection rule.",
        "",
        "## Paired results by cutoff",
        "",
        "Firm dispatch excludes all dependent jobs and separate inspection allowances. Conditional counts include the affected SOI and downstream jobs once each. Churn counts changed, added and removed firm assignments versus the same-cut baseline. Partial subtotals are shown only on equal priced aircraft. All monetary figures are synthetic units.",
        "",
        "| Workload | Cut | Finished / eligible | Priced | Booked / open | Conditional | Firm | Churn | Baseline full | Selected full | Partial baseline → selected | Board / forecast s |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|",
    ]
    for suite, scenes in result["views"].items():
        for scene, x in scenes.items():
            summary = x["compared_with_control"]
            moves = sum(summary[k] for k in ("changed", "added", "removed"))
            part = (
                f"{x['baseline_priced']:,} → {x['selected_priced']:,}"
                if x["selected"] is None
                else "—"
            )
            lines.append(
                f"| {suite} | {scene} | {x['finished']}/{x['eligible']} | {x['priced']} | {x['placed']:,}/{x['open']:,} | {x['conditional']:,} | {x['assigned']} | {moves} | {show(x['baseline'])} | {show(x['selected'])} | {part} | {x['board_s']:.2f} / {x['forecast_s']:.2f} |"
            )
    changed = selected["churn"]
    critical = selected["crew"]["critical"]
    train = selected["crew"]["development"]
    lines += [
        "",
        f"Versus the prior cutoff’s projection, the next firm shift kept {changed['kept']:,} assignments unchanged, changed {changed['changed']:,}, added {changed['added']:,} and removed {changed['removed']:,}. Every protected commitment was retained. Performance is scored separately against the prior frozen dispatch and the following completion facts.",
        "",
        f"Approved experience preferences satisfied {fraction(critical)} critical and {fraction(train)} development seats with {result['witnesses']:,} verified delayed starts. The synthetic training threshold is 150 minutes. Economic price, appointment times and protected work were checked before and after seat selection. Touch history alone never proves proficiency.",
        "",
        "| Outcome | Reason | Seats |",
        "|---|---|---:|",
    ]
    for key in ("skipped", "unmet"):
        for why, count in sorted(result[key].items()):
            lines.append(f"| {key} | {why} | {count:,} |")
    lines += [
        "",
        f"Real SOIs per active credited day averaged {result['daily']['low']:,.1f}–{result['daily']['high']:,.1f} by cut, including partial days. Peak {result['peak']['high']:,}. The 600–1,200 reference band is workload calibration only.",
        "",
        "## End-to-end delivery",
        "",
        f"{timings['cycles']}/{timings['cycles']} ordinary paths met 900 seconds from the earlier of input pull and cutoff, including {timings['fallbacks']} forced verified rebuilds. Worst ordinary board {timings['board']['high']:.2f} s and separate forecast {timings['forecast']['high']:.2f} s. Nine initial snapshots and nine exceptional recoveries are timed outside the gate. Each path included complete desktop and phone Chromium readback. These are local synthetic times.",
        "",
        "| Paths | Ordinary | Median board s | Max board s | Max forecast s | Fallback scene board s | Initial board s | Recovery board s |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, x in [
        ("All", timings),
        ("Selected", result["chosen_timing"]),
        *((mode, result["refresh"][mode]) for mode in MODES),
    ]:
        lines.append(
            f"| {name} | {x['cycles']} | {x['board']['median']:.2f} | {x['board']['high']:.2f} | {x['forecast']['high']:.2f} | {x['fallback']['high']:.2f} | {x['initial']['high']:.2f} | {x['recovery']['high']:.2f} |"
        )
    lines += [
        "",
        f"The three refresh modes reproduced identical board, crew, forecast, availability and closure artifacts over the same seven heldout shifts. {result['refresh_choice']} had the lowest ordinary median. Full rebuild is the clean comparison on the fault-injection shift. Both incremental paths pay for invalidation, recovery and independent reconstruction. All six methods use identical source mode per cut.",
        "",
        f"Measured at `{result['source_revision']}`. The command `python forward_study.py --measure results/forward-new` runs 135 paths and reopens every file. Use `python forward_decision.py --markdown` to regenerate this table, or `python forward_archive.py --verify` for the heldout physical recheck. See [the assumptions](FORWARD.md) and [the earlier arrivals-only study](FLEET_DECISION.md).",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=ROOT)
    parser.add_argument("--markdown", action="store_true")
    args = parser.parse_args()
    docs, refresh = read(args.evidence)
    result = report(docs, refresh)
    if args.markdown:
        print(
            markdown(result, next(d for d in docs if d["suite"] == "heldout")), end=""
        )
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
